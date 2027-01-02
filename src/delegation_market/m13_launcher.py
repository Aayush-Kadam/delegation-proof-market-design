"""M13 exact prospective split launcher. Never opens old holdouts."""
import argparse
import copy
import hashlib
import itertools
import json
from fractions import Fraction as F
from pathlib import Path
import sys

from . import m13_candidate as c
from . import m13_independent_oracle as o


def roster(split):
    if split=="dev":
        vals=(F(2,7),F(5,7)); horizons=(3,4); names=c.DEV
    elif split=="held":
        vals=(F(3,8),F(7,8));horizons=(5,);names=c.HELD
    else:raise ValueError("unknown split")
    pp=tuple((names[i],names[(i+1)%3]) for i in range(3))
    return tuple(itertools.product(vals,horizons,c.ALPHAS,pp))


def evaluate(v,H,alpha,labels):
    candidate=c.candidate_cell(v,H,alpha,labels)
    independent=o.verify(v,H,alpha,labels,candidate)
    return {"candidate":candidate,"oracle":independent,
            "pass":candidate["status"]==independent["status"]=="PASS"}


def controls():
    out={}
    v=F(3,4)
    def run(name,v,H,a,p):
        rec=evaluate(v,H,a,p)
        out[name]=rec
        return rec
    def refuse(name,fn):
        try:fn()
        except (c.Refuse,ValueError) as exc:out[name]={"pass":True,"reason":str(exc)}
        else:out[name]={"pass":False,"reason":"NOT_REFUSED"}
    x=run("analytic_policy_gap",v,3,F(0),(("FIXED",2),"CONTROL_REACTIVE"))
    r=x["candidate"].get("roles",[{}])[0]
    x["pass"] &= (r.get("baseline"),r.get("external_gap"),r.get("constant_gap"),
                   r.get("best"),r.get("dynamic_gap"))==("3/2","0","0","2","1/2")
    y=run("fixed_opponent",F(2,7),3,F(1,2),("D1",("FIXED",1)))
    q=y["candidate"].get("roles",[{}])[0]
    y["pass"] &= q.get("external_values")==q.get("constant_values") and q.get("external_values") is not None
    z=run("one_round",F(2,7),1,F(1),("D1","D2"))
    z["pass"] &= len(z["candidate"].get("roles",[]))==2 and all(
        row["best"]==max(row["constant_values"],key=F) and
        row["external_values"]==row["constant_values"] for row in z["candidate"]["roles"])
    m=c.table(v,F(1)); gh=c.grid(v,0);gl=c.grid(v,1)
    outside=max(sum((m[a,b][0]/2 for b in gl),F(0)) for a in gh)
    clair=sum((max(m[a,b][0] for a in gh)/2 for b in gl),F(0))
    out["no_current_bid_sight"]={"pass":outside==F(1,4) and clair==F(5,16),
                                "outside_max":str(outside),"illegal_clairvoyant":str(clair)}
    out["tie_payoff"]={"pass":m[v,v]==(F(1,8),F(0),v,F(7,8)) and
                      m[F(0),F(0)]==(F(1,2),v/2,F(0),(1+v)/2)}
    refuse("invalid_value",lambda:c.grid(F(1),0))
    refuse("invalid_alpha",lambda:c.table(v,F(5,4)))
    refuse("invalid_role",lambda:c.grid(v,True))
    refuse("invalid_stage",lambda:c.validate_state((),0,3,v))
    refuse("invalid_history_length",lambda:c.validate_state((),2,3,v))
    refuse("invalid_history_nonfraction",lambda:c.validate_state(((0,F(0)),),2,3,v))
    refuse("invalid_history_bid",lambda:c.validate_state(((F(1,3),F(0)),),2,3,v))
    refuse("invalid_distribution_negative",lambda:c.distribution((F(-1),F(2)),2))
    refuse("invalid_distribution_sum",lambda:c.distribution((F(1,3),F(1,3)),2))
    refuse("invalid_distribution_float",lambda:c.distribution((.5,.5),2))
    bad=copy.deepcopy(z["candidate"])
    if bad["status"]=="PASS":
        bad["roles"][0]["witness"].append(bad["roles"][0]["witness"][0])
        result=o.verify(F(2,7),1,F(1),("D1","D2"),bad)
        out["duplicate_witness"]={"pass":result["status"]=="HOLD" and
                                  "DUPLICATE_WITNESS" in result.get("reason",""),"receipt":result}
    else:out["duplicate_witness"]={"pass":False,"reason":"BASE_CONTROL_HOLD"}
    if y["candidate"]["status"]=="PASS":
        bad=copy.deepcopy(y["candidate"]);bad["baseline"]["total"][0]="0"
        result=o.verify(F(2,7),3,F(1,2),("D1",("FIXED",1)),bad)
        out["counterfeit_total"]={"pass":result["status"]=="HOLD" and
                                 "BASELINE_TOTAL" in result.get("reason",""),"receipt":result}
    else:out["counterfeit_total"]={"pass":False,"reason":"BASE_CONTROL_HOLD"}
    return out


def main(argv=None):
    if sys.flags.optimize:raise ValueError("optimized runtime prohibited")
    p=argparse.ArgumentParser()
    p.add_argument("--split",choices=("dev","held"),required=True)
    p.add_argument("--output",required=True)
    p.add_argument("--authority",required=True)
    a=p.parse_args(argv)
    allowed="reviewed-m13-development" if a.split=="dev" else "reviewed-m13-held"
    if a.authority!=allowed:raise ValueError("missing split authorization")
    dest=Path(a.output)
    # Exclusive incremental JSONL, never overwrite; preserve each cell and failures.
    with dest.open("x",encoding="utf-8") as f:
        def emit(row):
            f.write(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n")
            f.flush()
        emit({"status":"STARTED","split":a.split,"expected":36 if a.split=="dev" else 18})
        if a.split=="dev":
            results=controls()
            emit({"kind":"controls","results":results})
            if not all(v["pass"] for v in results.values()):
                emit({"status":"HOLD","reason":"CONTROL_FAILURE"});return 1
        success=0; rows=roster(a.split)
        for ix,(v,H,alpha,labels) in enumerate(rows):
            try:r=evaluate(v,H,alpha,labels)
            except Exception as exc:
                r={"pass":False,"reason":type(exc).__name__+":"+str(exc)}
            emit({"kind":"cell","idx":ix,"v":str(v),"H":H,"alpha":str(alpha),
                  "labels":labels,"receipt":r})
            success+=int(r["pass"])
        expected=36 if a.split=="dev" else 18
        good=success==len(rows)==expected
        emit({"status":"PASS" if good else "HOLD","expected":expected,
              "recorded":len(rows),"passed":success,"failed":len(rows)-success})
    print(json.dumps({"split":a.split,"receipt_sha":hashlib.sha256(dest.read_bytes()).hexdigest(),
                      "passed":success,"expected":expected}))
    return 0 if good else 1


if __name__=="__main__":raise SystemExit(main())
