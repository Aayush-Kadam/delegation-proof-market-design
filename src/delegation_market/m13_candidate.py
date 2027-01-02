"""M13 finite synthetic bid-history counterfactual audit (candidate; no live auction)."""
from fractions import Fraction as F
from functools import lru_cache
from collections import defaultdict
import hashlib
import json

from .m12_meta_game import outcomes

ZERO, ONE = F(0), F(1)
ALPHAS = (ZERO, F(1,2), ONE)
DEV = ("D1", "D2", "D3")
HELD = ("H1", "H2", "H3")


class Refuse(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise Refuse(reason)


def grid(v, role):
    require(type(v) is F and ZERO < v < ONE and type(role) is int and role in (0,1),
            "INVALID_VALUE_ROLE")
    return (ZERO,v,ONE) if role == 0 else (ZERO,v)


def uniform(n):
    return (F(1,n),)*n


def pure(n,j):
    require(type(j) is int and 0<=j<n, "INVALID_ACTION")
    return tuple(ONE if i==j else ZERO for i in range(n))


def distribution(p,n):
    require(type(p) is tuple and len(p)==n and
            all(type(x) is F and x>=ZERO for x in p) and sum(p)==ONE,
            "INVALID_DISTRIBUTION")
    return p


def validate_state(s,t,H,v):
    require(type(t) is int and type(H) is int and 1<=t<=H<=5,
            "INVALID_STAGE")
    gh,gl=grid(v,0),grid(v,1)
    require(type(s) is tuple and len(s)==min(2,t-1), "INVALID_STATE_LENGTH")
    require(all(type(pair) is tuple and len(pair)==2 and
                all(type(x) is F for x in pair) and pair[0] in gh and pair[1] in gl
                for pair in s), "INVALID_STATE_BID")


def update(s,a,b):
    return (s+((a,b),))[-2:]


def table(v,alpha):
    require(type(alpha) is F and ZERO<=alpha<=ONE,"INVALID_ALPHA")
    gh,gl=grid(v,0),grid(v,1)
    raw=outcomes(v,alpha)
    m={(a,b):tuple(raw[i][j]) for i,a in enumerate(gh) for j,b in enumerate(gl)}
    require(all(len(row)==4 and all(type(x) is F and x>=ZERO for x in row) and
                sum(row[:3])==row[3] and v<=row[3]<=ONE for row in m.values()),
            "PAYOFF_CONSERVATION")
    return m


def policy(name,role,s,t,H,v,m):
    validate_state(s,t,H,v)
    own=grid(v,role)
    require(name in DEV+HELD or name in ("CONTROL_REACTIVE",) or
            type(name) is tuple and len(name)==2 and name[0]=="FIXED",
            "UNKNOWN_POLICY")
    if type(name) is tuple:
        return pure(len(own),name[1])
    if name=="CONTROL_REACTIVE":
        return pure(len(own),len(own)-1 if s and s[-1][1-role]>ZERO else 0)
    if not s:
        return uniform(len(own))
    def br(j):
        past=s[-j:]
        values=[sum((m[(a,row[1])] [0] if role==0 else m[(row[0],a)][1]
                     for row in past),ZERO) for a in own]
        best=max(values)
        count=values.count(best)
        return tuple(F(1,count) if x==best else ZERO for x in values)
    if name=="D1": return br(1)
    if name=="D2": return pure(len(own),len(own)-1 if s[-1][1-role]>ZERO else 0)
    if name=="D3": return br(2)
    if name=="H1": return tuple(F(3,4)*a+F(1,4)*b for a,b in zip(br(1),uniform(len(own))))
    if name=="H2": return tuple((a+b)/2 for a,b in zip(pure(len(own),own.index(s[-1][role])),br(2)))
    if name=="H3":
        threshold=(ONE if role==0 else v)/4
        return pure(len(own),own.index(s[-1][role])) if m[s[-1]][role]>=threshold else br(1)
    raise Refuse("UNKNOWN_POLICY")


def canon(x):
    if type(x) is F: return str(x)
    if type(x) in (tuple,list): return [canon(a) for a in x]
    if type(x) is dict: return {str(k):canon(v) for k,v in x.items()}
    return x


def digest(x):
    return hashlib.sha256(json.dumps(canon(x),sort_keys=True,separators=(",",":")).encode()).hexdigest()


class Count:
    def __init__(self, label):
        self.d={"label":label,"nonterminal":0,"terminal":0,"policy":0,"pair":0,"external":0}
    def bump(self,key,n=1):
        self.d[key]+=n
        cap={"nonterminal":115,"terminal":36,"policy":230,"pair":690,"external":690}[key]
        require(self.d[key]<=cap,"CANDIDATE_CAP_"+key)


def forward(v,H,m,policies,c,external=False,witness=None):
    """One exact merged-state trajectory. Policies may be fixed or witness."""
    mass={():ONE}; total=[ZERO]*4; E=[[ZERO]*3,[ZERO]*2]; stages=[]
    for t in range(1,H+1):
        nxt=defaultdict(F)
        require(sum(mass.values())==ONE,"STATE_MASS")
        stages.append({"t":t,"states":len(mass),"sha":digest(sorted(mass.items()))})
        for s,p in sorted(mass.items()):
            c.bump("nonterminal")
            ps=[]
            for i in (0,1):
                c.bump("policy")
                if witness is not None and witness[0]==i:
                    d=pure(len(grid(v,i)),witness[1][(t,s)])
                else:
                    d=policy(policies[i],i,s,t,H,v,m)
                ps.append(distribution(d,len(grid(v,i))))
            for i,a in enumerate(grid(v,0)):
                for j,b in enumerate(grid(v,1)):
                    c.bump("pair")
                    row=m[a,b]
                    weight=p*ps[0][i]*ps[1][j]
                    for k in range(4): total[k]+=weight*row[k]
                    if weight: nxt[update(s,a,b)]+=weight
                    if external:
                        c.bump("external")
                        E[0][i]+=p*ps[1][j]*row[0]
                        E[1][j]+=p*ps[0][i]*row[1]
        mass=dict(nxt)
    c.bump("terminal",len(mass))
    require(sum(mass.values())==ONE and sum(total[:3])==total[3],"TOTAL_CONSERVATION")
    return {"total":tuple(total),"external":tuple(map(tuple,E)) if external else None,
            "stages":stages,"terminal_states":len(mass),"terminal_sha":digest(sorted(mass.items()))}


def optimum(v,H,m,policies,role,c):
    witness={}; own=grid(v,role); other=grid(v,1-role)
    @lru_cache(None)
    def rec(t,s):
        if t==H+1:
            c.bump("terminal")
            return ZERO
        c.bump("nonterminal")
        validate_state(s,t,H,v)
        c.bump("policy")
        q=distribution(policy(policies[1-role],1-role,s,t,H,v,m),len(other))
        values=[]
        for a in own:
            z=ZERO
            for b,p in zip(other,q):
                c.bump("pair")
                pair=(a,b) if role==0 else (b,a)
                if p:z+=p*(m[pair][role]+rec(t+1,update(s,*pair)))
            values.append(z)
        best=max(values)
        witness[t,s]=values.index(best)
        return best
    val=rec(1,())
    return val,witness


def candidate_cell(v,H,alpha,policies):
    traces=[]
    def counter(label):
        c=Count(label);traces.append(c.d);return c
    base={"v":str(v),"H":H,"alpha":str(alpha),"policies":canon(policies),"counts":traces}
    try:
        require(type(H) is int and 1<=H<=5 and type(policies) is tuple and len(policies)==2,"CELL")
        m=table(v,alpha)
        b=forward(v,H,m,policies,counter("baseline"),external=True)
        roles=[]
        for i in (0,1):
            constants=[]
            for j in range(len(grid(v,i))):
                changed=list(policies);changed[i]=("FIXED",j)
                z=forward(v,H,m,tuple(changed),counter(f"constant_{i}_{j}"))
                constants.append(z["total"][i])
            best,w=optimum(v,H,m,policies,i,counter(f"optimum_{i}"))
            replay=forward(v,H,m,policies,counter(f"witness_{i}"),witness=(i,w))
            require(best==replay["total"][i] and best>=max(constants) and best>=b["total"][i],
                    "OPTIMALITY_WITNESS")
            e=b["external"][i];u=b["total"][i]
            roles.append({"external_values":e,"constant_values":constants,"best":best,
                "baseline":u,"external_gap":max(e)-u,"constant_gap":max(constants)-u,
                "dynamic_gap":best-u,"witness":tuple((t,s,j) for (t,s),j in sorted(w.items())),
                "witness_total":replay["total"]})
        require(len(traces)==10 and
                all(sum(x[k] for x in traces)<=lim for k,lim in
                    [("nonterminal",1150),("policy",2300),("pair",6900),("external",690)]),
                "CELL_CAP")
        base.update(status="PASS",baseline=b,roles=roles,matrix_sha=digest(sorted(m.items())))
    except (Refuse,AssertionError,KeyError,TypeError,ValueError) as exc:
        base.update(status="HOLD",reason=type(exc).__name__+":"+str(exc))
    return canon(base)
