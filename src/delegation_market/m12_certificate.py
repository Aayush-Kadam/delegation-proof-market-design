"""Optional M12 exact receipt checker and replay entry point (private proposal).

Keep m12_meta_game.py byte-identical to the preregistered runner.
No historical holdout is opened automatically; replay writes only an explicit new output file.
"""
from __future__ import annotations
import argparse, hashlib, itertools, json, math, re, sys
from fractions import Fraction as F
from pathlib import Path
from . import m12_meta_game as m

ORIGINAL_SHA={
    "dev":"ba9929be9d33673407164f6bda8ad1780737e17bebd6f24212266eaa308d3bf6",
    "held":"fd24829d8307df0a1419cc14c19e60799146ff50c807ea78ae4e4ad443cc37b7",
}
ALPHA=tuple(F(i,4) for i in range(5))
METRICS=(2,3,4)

def require(test, msg):
    if not test: raise ValueError(msg)

def expected_cells(split):
    require(split in ORIGINAL_SHA,"unknown split")
    if split=="dev":
        return list(itertools.product(map(F,("1/4","1/2","3/4")),(3,6),((F(0),F(0)),(F(1,200),F(1,100)))))
    return list(itertools.product(map(F,("1/3","2/3","5/6")),(4,7),((F(1,100),F(1,200)),(F(0),F(1,50)))))

def canonical_frac(s):
    require(type(s) is str and len(s)<=128 and re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*)?",s) is not None,"fraction must be a bounded rational string")
    v=F(s)
    require(str(v)==s,"fraction must be canonical")
    return v

def sparse(items,n):
    require(type(items) is list and len(items)<=n,"invalid sparse witness shape")
    out={}
    for item in items:
        require(type(item) is list and len(item)==2,"invalid sparse entry shape")
        k,v=item
        require(type(k) is int and 0<=k<n and k not in out,"invalid or duplicate witness index")
        a=canonical_frac(v)
        require(a>0,"sparse entry must be positive")
        out[k]=a
    return out

def verify_certificate(vals,rows,metric,bound):
    require(type(bound) is dict and {"lo","hi","exact","dual","primal"}<=set(bound),"invalid certificate shape")
    n=len(vals); c=[v[metric] for v in vals]
    lo=canonical_frac(bound["lo"]);hi=canonical_frac(bound["hi"])
    require(bound["exact"] is True and lo==hi,"not an exact optimal certificate")
    lam=sparse(bound["dual"],len(rows));p=sparse(bound["primal"],n)
    require(sum(p.values())==1,"primal mass differs from one")
    for row in rows:
        require(sum((row[j]*v for j,v in p.items()),F(0))>=0,"primal is not CE")
    require(sum((c[j]*v for j,v in p.items()),F(0))==hi,"primal objective differs")
    for j in range(n):
        require(c[j]>=lo+sum((rows[r][j]*v for r,v in lam.items()),F(0)),"dual constraint violated")
    return lo

def normalized_menu(a,b): return [[list(x) for x in a],[list(x) for x in b]]

def no_duplicate_keys(pairs):
    out={}
    for k,v in pairs:
        require(k not in out,"duplicate JSON key")
        out[k]=v
    return out

def bounded_int(s):
    require(len(s)<=64,"oversized JSON integer")
    return int(s)

def bounded_float(s):
    require(len(s)<=128,"oversized JSON float")
    v=float(s);require(math.isfinite(v),"nonfinite JSON number");return v

def reject_constant(s):
    raise ValueError("nonfinite JSON constant: "+s)

def verify_bytes(data, split, original=True):
    require(not sys.flags.optimize,"optimized interpreter prohibited: frozen runner uses asserts")
    require(type(data) is bytes and len(data)<2_000_000,"invalid receipt byte input")
    require(split in ORIGINAL_SHA,"unknown split")
    sha=hashlib.sha256(data).hexdigest()
    if original: require(sha==ORIGINAL_SHA[split],"archive receipt SHA mismatch")
    try:
        rec=json.loads(data,object_pairs_hook=no_duplicate_keys,parse_int=bounded_int,parse_float=bounded_float,parse_constant=reject_constant)
    except (RecursionError,UnicodeError) as e:
        raise ValueError("invalid JSON nesting or encoding") from e
    expect=expected_cells(split)
    require(type(rec) is list and len(rec)==len(expect),"wrong cell denominator")
    profiles=certs=0;gate_count={"PASS":0,"FAIL":0,"HOLD":0}
    for cell,(v,H,cost) in zip(rec,expect):
        require(type(cell) is dict and set(cell)=={"v","H","cost","results"},"invalid cell shape")
        require(cell["v"]==str(v) and type(cell["H"]) is int and cell["H"]==H and cell["cost"]==list(map(str,cost)),"cell identity/order mismatch")
        rr=cell["results"]
        require(type(rr) is list and len(rr)==len(ALPHA),"wrong mechanism denominator")
        minima=[]
        for result,alpha in zip(rr,ALPHA):
            require(type(result) is dict and set(result)=={"alpha","menu","profiles","pure","matrixSHA256","bounds","gates"},"invalid mechanism shape")
            require(result["alpha"]==str(alpha),"wrong mechanism identity/order")
            A,B,vals,rows,pure=m.game(v,alpha,H,cost,split=="held")
            require(result["menu"]==normalized_menu(A,B),"menu/budget mismatch")
            require(type(result["profiles"]) is int and result["profiles"]==len(vals),"profile denominator mismatch")
            require(result["matrixSHA256"]==hashlib.sha256(json.dumps([[str(x) for x in row] for row in vals],separators=(",",":")).encode()).hexdigest(),"payoff matrix hash mismatch")
            pp=[[list(A[j//len(B)]),list(B[j%len(B)])] for j in pure]
            require(result["pure"]==pp,"pure equilibrium witness mismatch")
            bounds=result["bounds"]
            require(type(bounds) is list and len(bounds)==len(METRICS),"metric denominator mismatch")
            for b in bounds:
                require(type(b) is dict and set(b)=={"lo","hi","exact","dual","primal","source","approx"},"invalid certificate record shape")
                require(type(b["approx"]) in (int,float) and math.isfinite(b["approx"]),"invalid numeric diagnostic")
                require(b["source"] in ("verified_primal","pure","all_profiles"),"invalid source field")
            minima.append([verify_certificate(vals,rows,metric,bound) for metric,bound in zip(METRICS,bounds)])
            profiles+=len(vals);certs+=len(METRICS)
        for result,metricvals in zip(rr,minima):
            gates=["PASS" if val>=minima[4 if i==0 else 0][i] else "FAIL" for i,val in enumerate(metricvals)]
            require(result["gates"]==gates,"gate classification differs from exact values")
            for g in gates:gate_count[g]+=1
    require(profiles==(3360 if split=="dev" else 5400) and certs==180,"wrong final denominator")
    return {"split":split,"cells":len(expect),"profiles":profiles,"exact_minimum_ce_certificates":certs,
            "gate_counts":gate_count,"sha256":sha,"original_archive_sha_verified":original}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    verify=sub.add_parser("verify");verify.add_argument("--split",choices=ORIGINAL_SHA,required=True)
    verify.add_argument("--input",required=True,help="Private receipt path or - for stdin")
    verify.add_argument("--fresh",action="store_true",help="Check exact certificates without archived byte identity")
    replay=sub.add_parser("replay");replay.add_argument("--split",choices=ORIGINAL_SHA,required=True)
    replay.add_argument("--output",required=True,help="New, nonexisting private file; never overwritten")
    replay.add_argument("--ack-new-held",action="store_true",help="Explicitly replay new M12 synthetic held cells, not original historical holdout")
    a=p.parse_args(argv)
    if a.command=="verify":
        if a.input=="-": data=sys.stdin.buffer.read(2_000_001)
        else:
            with Path(a.input).open("rb") as f:data=f.read(2_000_001)
        print(json.dumps(verify_bytes(data,a.split,original=not a.fresh),sort_keys=True))
        return
    require(a.split!="held" or a.ack_new_held,"held replay requires acknowledgement")
    require(not Path(a.output).exists(),"output already exists")
    data=json.dumps(m.run(a.split=="held"),separators=(",",":"),sort_keys=True).encode()
    receipt=verify_bytes(data,a.split,original=False)
    with Path(a.output).open("xb") as f:f.write(data)
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__": main()
