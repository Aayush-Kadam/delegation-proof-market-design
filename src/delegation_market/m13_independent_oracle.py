"""Independent full-history oracle for M13, stdlib rational recursion only."""
from fractions import Fraction as Q
from collections import defaultdict
import hashlib
import json

Z, O = Q(0), Q(1)


class AuditError(ValueError):
    pass


def check(value, reason):
    if not value:
        raise AuditError(reason)


def actions(v,i):
    check(type(i) is int and i in (0,1) and type(v) is Q and 0<v<1,"ROLE_VALUE")
    return [Z,v,O] if i==0 else [Z,v]


def payoff(v,alpha,h,l):
    check(h in actions(v,0) and l in actions(v,1),"BID")
    wh=O if h>l else Z if h<l else Q(1,2)
    cost=min(h,l)+alpha*abs(h-l)
    u=wh*(1-cost);w=(1-wh)*(v-cost)
    wealth=wh+(1-wh)*v
    check(u>=0 and w>=0 and cost>=0 and u+w+cost==wealth,"PAYOFF")
    return (u,w,cost,wealth)


def probs(v,alpha,label,i,history,t,H):
    a=actions(v,i)
    check(type(t) is int and 1<=t<=H<=5 and len(history)==t-1,"HISTORY")
    check(all(type(x) is tuple and len(x)==2 and all(type(z) is Q for z in x)
              and x[0] in actions(v,0) and x[1] in actions(v,1) for x in history),"STATE")
    def equal(): return [O/len(a) for _ in a]
    def atom(x): return [O if z==x else Z for z in a]
    def best(j):
        if not history:return equal()
        hs=history[max(0,len(history)-j):]
        scores=[]
        for x in a:
            vals=[]
            for h,l in hs:
                vals.append(payoff(v,alpha,x,l)[0] if i==0 else payoff(v,alpha,h,x)[1])
            scores.append(sum(vals,Z))
        maximum=max(scores)
        return [O/scores.count(maximum) if x==maximum else Z for x in scores]
    if isinstance(label,tuple) and len(label)==2 and label[0]=="FIXED":
        check(type(label[1]) is int and 0<=label[1]<len(a),"FIXED")
        p=atom(a[label[1]])
    elif label=="CONTROL_REACTIVE":
        p=atom(a[-1] if history and history[-1][1-i]>0 else a[0])
    elif not history:
        check(label in ("D1","D2","D3","H1","H2","H3"),"LABEL");p=equal()
    elif label=="D1":p=best(1)
    elif label=="D2":p=atom(a[-1] if history[-1][1-i]>0 else a[0])
    elif label=="D3":p=best(2)
    elif label=="H1":p=[(3*x+y)/4 for x,y in zip(best(1),equal())]
    elif label=="H2":p=[(x+y)/2 for x,y in zip(best(2),atom(history[-1][i]))]
    elif label=="H3":
        old=history[-1]; threshold=(O if i==0 else v)/4
        p=atom(old[i]) if payoff(v,alpha,*old)[i]>=threshold else best(1)
    else:raise AuditError("LABEL")
    check(len(p)==len(a) and all(type(x) is Q and x>=0 for x in p) and sum(p)==1,"PROBABILITY")
    return p


class Count:
    def __init__(self,label):
        self.d={"label":label,"nodes":0,"terminal":0,"policy":0,"pair":0,"external":0}
    def bump(self,k,n=1):
        self.d[k]+=n
        cap={"nodes":9331,"terminal":7776,"policy":18662,"pair":55986,"external":55986}[k]
        check(self.d[k]<=cap,"ORACLE_CAP_"+k)


def enumerate_fixed(v,H,alpha,labels,c,external=False,witness=None):
    T=[Z]*4;E=[[Z]*3,[Z]*2]
    occupancy=[defaultdict(Q) for _ in range(H+1)]
    def visit(history,p):
        c.bump("nodes")
        t=len(history)+1
        occupancy[t-1][history[-2:]]+=p
        if t==H+1:
            c.bump("terminal");return
        d=[]
        for i in (0,1):
            c.bump("policy")
            if witness is not None and witness[0]==i:
                j=witness[1][t,history[-2:]]
                ai=actions(v,i)
                check(type(j) is int and 0<=j<len(ai),"WITNESS_ACTION")
                d.append([O if k==j else Z for k in range(len(ai))])
            else:d.append(probs(v,alpha,labels[i],i,history,t,H))
        for i,h in enumerate(actions(v,0)):
            for j,l in enumerate(actions(v,1)):
                c.bump("pair")
                u=payoff(v,alpha,h,l)
                weight=p*d[0][i]*d[1][j]
                for k in range(4):T[k]+=weight*u[k]
                if external:
                    c.bump("external")
                    E[0][i]+=p*d[1][j]*u[0]
                    E[1][j]+=p*d[0][i]*u[1]
                if weight:visit(history+((h,l),),weight)
    visit((),O)
    check(all(sum(x.values())==O for x in occupancy) and sum(T[:3])==T[3],"MASS_TOTAL")
    return tuple(T),tuple(map(tuple,E)),occupancy


def optimize_history(v,H,alpha,labels,i,c):
    # No memoization or merged-state candidate code.
    def opt(history):
        c.bump("nodes")
        t=len(history)+1
        if t==H+1:c.bump("terminal");return Z
        c.bump("policy")
        op=probs(v,alpha,labels[1-i],1-i,history,t,H)
        whole=[]
        for a in actions(v,i):
            expected=Z
            for b,p in zip(actions(v,1-i),op):
                c.bump("pair")
                h,l=(a,b) if i==0 else (b,a)
                if p:
                    expected+=p*(payoff(v,alpha,h,l)[i]+opt(history+((h,l),)))
            whole.append(expected)
        return max(whole)
    return opt(())


def content_sha(items):
    # Independent representation: fractions serialized recursively as exact strings.
    def convert(x):
        if type(x) is Q:return str(x)
        if type(x) in (list,tuple):return [convert(p) for p in x]
        return x
    raw=json.dumps(convert(items),sort_keys=True,separators=(",",":")).encode()
    return hashlib.sha256(raw).hexdigest()


def verify(v,H,alpha,labels,candidate):
    traces=[]
    def make(label):
        c=Count(label);traces.append(c.d);return c
    result={"counts":traces,"status":"HOLD"}
    try:
        check(candidate["status"]=="PASS","CANDIDATE_HOLD")
        matrix=[((h,l),payoff(v,alpha,h,l)) for h in actions(v,0) for l in actions(v,1)]
        check(content_sha(matrix)==candidate["matrix_sha"],"MATRIX")
        T,E,occupancy=enumerate_fixed(v,H,alpha,labels,make("baseline"),external=True)
        check(list(map(str,T))==candidate["baseline"]["total"],"BASELINE_TOTAL")
        check([list(map(str,x)) for x in E]==candidate["baseline"]["external"],"EXTERNAL")
        check([len(x) for x in occupancy[:-1]]==[s["states"] for s in candidate["baseline"]["stages"]]
              and len(occupancy[-1])==candidate["baseline"]["terminal_states"],"STATE_COUNTS")
        check([content_sha(sorted(x.items())) for x in occupancy[:-1]]==
              [s["sha"] for s in candidate["baseline"]["stages"]]
              and content_sha(sorted(occupancy[-1].items()))==candidate["baseline"]["terminal_sha"],"FULL_STATE_MASS")
        for i in (0,1):
            c=candidate["roles"][i]
            constant=[]
            for j in range(len(actions(v,i))):
                policy=list(labels);policy[i]=("FIXED",j)
                u,_,_=enumerate_fixed(v,H,alpha,tuple(policy),make(f"constant_{i}_{j}"))
                constant.append(u[i])
            optimal=optimize_history(v,H,alpha,labels,i,make(f"optimum_{i}"))
            witness={}
            for t,state,j in c["witness"]:
                key=t,tuple((Q(h),Q(l)) for h,l in state)
                check(key not in witness,"DUPLICATE_WITNESS")
                witness[key]=j
            replay,_,_=enumerate_fixed(v,H,alpha,labels,make(f"witness_{i}"),witness=(i,witness))
            check(list(map(str,constant))==c["constant_values"] and str(optimal)==c["best"]
                  and replay[i]==optimal and list(map(str,replay))==c["witness_total"],"OPTIMUM")
            u=T[i]
            check(str(u)==c["baseline"] and str(max(E[i])-u)==c["external_gap"]
                  and str(max(constant)-u)==c["constant_gap"] and str(optimal-u)==c["dynamic_gap"],
                  "GAPS")
        check(len(traces)==10 and all(sum(r[k] for r in traces)<=limit for k,limit in
              [("nodes",93310),("policy",186620),("pair",559860),("external",55986)]),"TOTAL_CAP")
        result["status"]="PASS"
    except (AuditError,AssertionError,KeyError,TypeError,ValueError) as exc:
        result["reason"]=type(exc).__name__+":"+str(exc)
    return result
