from fractions import Fraction as F
import itertools,sys,json,hashlib
import numpy as np
from scipy.optimize import linprog

ZERO=F(0); ONE=F(1)
def mean(p,u): return sum((a*b for a,b in zip(p,u)),ZERO)
def uniform(n): return (F(1,n),)*n
def argmax(u):
    ix=[i for i,a in enumerate(u) if a==max(u)]
    return tuple(F(1,len(ix)) if i in ix else ZERO for i in range(len(u)))
def quant(p,M=32):
    x=[a*M for a in p]; k=[a.numerator//a.denominator for a in x];rem=M-sum(k)
    for j in sorted(range(len(k)),key=lambda i:(-(x[i]-k[i]),i))[:rem]: k[j]+=1
    assert sum(k)==M and min(k)>=0
    return tuple(F(i,M) for i in k)
def menus(n,H,held):
    return [('fixed',i) for i in range(n)]+[('uniform',0)]+[(f,b) for f in (['FTL','QRM','QBR'] if held else ['FTL','QRM']) for b in [1,H-1]]
def init(n,k):
    f,b=k
    return (tuple(ONE if i==b else ZERO for i in range(n)) if f=='fixed' else uniform(n),[ZERO]*n)
def update(state,k,u,t):
    p,s=state; f,b=k
    if f in ('fixed','uniform') or t>b: return state
    if f=='FTL':
        s=[a+b for a,b in zip(s,u)];p=argmax(s)
    elif f=='QRM':
        r=mean(p,u);s=[a+b-r for a,b in zip(s,u)]
        z=[max(a,ZERO) for a in s];w=sum(z)
        p=quant(tuple(a/w for a in z)) if w else uniform(len(z))
    elif f=='QBR': p=argmax(u)
    else: raise AssertionError(f)
    assert sum(p)==ONE and min(p)>=0
    return p,s
def outcomes(v,alpha):
    H=[ZERO,v,ONE];L=[ZERO,v]
    mat=[]
    for a in H:
        row=[]
        for b in L:
            w=ONE if a>b else ZERO if a<b else F(1,2)
            pay=alpha*max(a,b)+(ONE-alpha)*min(a,b)
            U=w*(ONE-pay);V=(ONE-w)*(v-pay)
            W=w+(ONE-w)*v
            assert U>=0 and V>=0 and pay>=0 and U+V+pay==W
            row.append((U,V,pay,W))
        mat.append(row)
    return mat
def profile(v,a,H,cs,k,l):
    mat=outcomes(v,a); S=init(3,k); T=init(2,l);tot=[ZERO]*4
    for t in range(1,H+1):
        p,q=S[0],T[0]
        z=[sum((p[i]*q[j]*mat[i][j][m] for i in range(3) for j in range(2)),ZERO) for m in range(4)]
        assert z[0]+z[1]+z[2]==z[3] and min(z)>=0 and v<=z[3]<=ONE
        tot=[a+b for a,b in zip(tot,z)]
        u=[sum((q[j]*mat[i][j][0] for j in range(2)),ZERO) for i in range(3)]
        w=[sum((p[i]*mat[i][j][1] for i in range(3)),ZERO) for j in range(2)]
        S,T=update(S,k,u,t),update(T,l,w,t)
    u,w,r,g=[a/H for a in tot]
    c1=cs[0]*(k[1] if k[0] not in ('fixed','uniform') else 0)/H
    c2=cs[1]*(l[1] if l[0] not in ('fixed','uniform') else 0)/H
    assert u-c1+w-c2+r==g-c1-c2
    return (u-c1,w-c2,r,g,g-c1-c2)
def game(v,a,H,cs,held):
    A=menus(3,H,held);B=menus(2,H,held);K=len(A);L=len(B)
    vals=[profile(v,a,H,cs,i,j) for i in A for j in B]
    rows=[]
    for i,i2 in itertools.permutations(range(K),2):
        rows.append([vals[x*L+y][0]-vals[i2*L+y][0] if i==x else ZERO for x in range(K) for y in range(L)])
    for j,j2 in itertools.permutations(range(L),2):
        rows.append([vals[x*L+y][1]-vals[x*L+j2][1] if j==y else ZERO for x in range(K) for y in range(L)])
    pure=[j for j in range(K*L) if min(row[j] for row in rows)>=0]
    # independently check each pure via payoff vector
    pure2=[i*L+j for i in range(K) for j in range(L) if vals[i*L+j][0]==max(vals[x*L+j][0] for x in range(K)) and vals[i*L+j][1]==max(vals[i*L+y][1] for y in range(L))]
    assert pure==pure2
    return A,B,vals,rows,pure
def linear_solution(eqs,n):
    # rectangular rational systems, select independent pivots, reject inconsistent
    M=[list(row) for row in eqs];r=0
    for j in range(n):
        ix=next((i for i in range(r,len(M)) if M[i][j]),None)
        if ix is None: return None
        M[r],M[ix]=M[ix],M[r];v=M[r][j];M[r]=[a/v for a in M[r]]
        for i in range(len(M)):
            if i!=r and M[i][j]:
                v=M[i][j];M[i]=[a-v*b for a,b in zip(M[i],M[r])]
        r+=1
    if any(any(row[:-1]) or row[-1] for row in M[n:]):return None
    return [M[i][-1] for i in range(n)]
def cert(vals,rows,pure,metric):
    c=[p[metric] for p in vals];n=len(c)
    X=np.array(rows,dtype=float)
    res=linprog(np.array(c,dtype=float), A_ub=-X,b_ub=np.zeros(len(rows)),A_eq=np.ones((1,n)),b_eq=[1.0],bounds=(0,None),method='highs')
    if not res.success: raise RuntimeError(res.message)
    # exact primal: solve active equations restricted to numerical support
    support=[i for i,p in enumerate(res.x) if p>1e-8]
    active=[i for i,s in enumerate(X@res.x) if abs(s)<1e-8]
    eqs=[[ONE]*len(support)+[ONE]]+[[rows[r][j] for j in support]+[ZERO] for r in active]
    p=linear_solution(eqs,len(support))
    pvec=None
    if p is not None and min(p)>=0 and sum(p)==ONE and all(sum((row[j]*v for j,v in zip(support,p)),ZERO)>=0 for row in rows):
        pvec=[ZERO]*n
        for j,v in zip(support,p): pvec[j]=v
    # exact dual attempt on active multipliers, equality for binding columns
    lam=[max(0.,-v) for v in res.ineqlin.marginals]
    ds=[i for i,v in enumerate(lam) if v>1e-9]
    mu0=res.eqlin.marginals[0]
    approx=np.array(c,dtype=float)-mu0-X.T@np.array(lam)
    binding=[i for i,v in enumerate(approx) if abs(v)<1e-8]
    sol=linear_solution([[ONE]+[rows[r][j] for r in ds]+[c[j]] for j in binding],len(ds)+1)
    dual=[ZERO]*len(rows)
    if sol is not None and min(sol[1:],default=ZERO)>=0 and all(sol[0]+sum((rows[r][j]*v for r,v in zip(ds,sol[1:])),ZERO)<=c[j] for j in range(n)):
        for r,v in zip(ds,sol[1:]):dual[r]=v
    else:
        for r in ds:dual[r]=F(lam[r]).limit_denominator(10**8)
    nz=[(r,v) for r,v in enumerate(dual) if v]
    lo=min(c[j]-sum((rows[r][j]*v for r,v in nz),ZERO) for j in range(n))
    assert all(v>=0 for _,v in nz) and all(lo+sum((rows[r][j]*v for r,v in nz),ZERO)<=c[j] for j in range(n))
    # valid independent direct fallback
    if min(c)>lo: lo=min(c);nz=[]
    upper=max(c);src='all_profiles'
    if pure:
        j=min(pure,key=lambda i:c[i]);upper=c[j];src='pure'
        if pvec is None: pvec=[ONE if i==j else ZERO for i in range(n)]
    if pvec is not None:
        assert sum(pvec)==ONE and min(pvec)>=0
        assert all(mean(pvec,row)>=0 for row in rows)
        pu=mean(pvec,c)
        if pu<=upper:upper=pu;src='verified_primal'
    assert lo<=upper
    return dict(lo=str(lo),hi=str(upper),exact=lo==upper,approx=res.fun,dual=[(i,str(a)) for i,a in nz],primal=[(i,str(p)) for i,p in enumerate(pvec) if p] if pvec is not None else None,source=src)
def run(held):
    vs=[F(1,3),F(2,3),F(5,6)] if held else [F(1,4),F(1,2),F(3,4)]
    hs=[4,7] if held else [3,6]; css=[(F(1,100),F(1,200)),(ZERO,F(1,50))] if held else [(ZERO,ZERO),(F(1,200),F(1,100))]
    alphas=[F(i,4) for i in range(5)];out=[]
    for v,H,cs in itertools.product(vs,hs,css):
        result=[]
        for a in alphas:
            A,B,vals,rows,pure=game(v,a,H,cs,held)
            z=[cert(vals,rows,pure,metric) for metric in [2,3,4]]
            result.append(dict(alpha=str(a),menu=[A,B],profiles=len(vals),pure=[(A[j//len(B)],B[j%len(B)]) for j in pure],matrixSHA256=hashlib.sha256(json.dumps([[str(v) for v in r] for r in vals],separators=(',',':')).encode()).hexdigest(),bounds=z))
        def cmp(a,b):
            return 'PASS' if F(a['lo'])>=F(b['hi']) else 'FAIL' if F(a['hi'])<F(b['lo']) else 'HOLD'
        for z in result: z['gates']=[cmp(z['bounds'][i],result[4 if i==0 else 0]['bounds'][i]) for i in range(3)]
        out.append(dict(v=str(v),H=H,cost=[str(c) for c in cs],results=result))
    return out
if __name__=='__main__':
    held=sys.argv[-1]=='held'
    o=run(held)
    s=json.dumps(o,separators=(',',':'),sort_keys=True)
    print('SHA256',hashlib.sha256(s.encode()).hexdigest(),'BYTES',len(s),'EXACT',sum(z['exact'] for c in o for r in c['results'] for z in r['bounds']),'CERTS',sum(len(r['bounds']) for c in o for r in c['results']),'PROFILES',sum(r['profiles'] for c in o for r in c['results']))
    for c in o:
        print(c['v'],c['H'],c['cost'],[(r['alpha'],len(r['pure']),[tuple(round(float(F(z[k])),8) for k in ['lo','hi']) for z in r['bounds']],r['gates']) for r in c['results']])
    for a in range(5):
        print('SUMMARY',o[0]['results'][a]['alpha'],[sum(c['results'][a]['gates'][k]==s for c in o for k in range(3)) for s in ['PASS','FAIL','HOLD']], 'all-pass-cells',sum(c['results'][a]['gates']==['PASS']*3 for c in o))
