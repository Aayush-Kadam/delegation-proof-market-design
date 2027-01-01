"""Dedicated optional M12 tests; run via unittest after installing the m12 extra."""
import copy
import itertools
import json
import os
from pathlib import Path
import unittest
from fractions import Fraction as F

from delegation_market import m12_meta_game as m
from delegation_market.m12_certificate import verify_bytes,verify_certificate,main
from delegation_market.mechanisms import run_auction

class M12ReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root=Path(os.environ.get("M12_EVIDENCE_DIR","results/m12"))
        cls.dev=(root/"dev_exact_receipts.json").read_bytes()
        cls.held=(root/"held_exact_receipts.json").read_bytes()

    @staticmethod
    def dump(o):return json.dumps(o,separators=(",",":"),sort_keys=True).encode()

    def altered(self,change):
        o=json.loads(self.dev)
        change(o)
        return self.dump(o)

    def test_exact_original_dev(self):
        z=verify_bytes(self.dev,"dev")
        self.assertEqual((z["profiles"],z["exact_minimum_ce_certificates"]),(3360,180))

    def test_exact_original_held(self):
        z=verify_bytes(self.held,"held")
        self.assertEqual((z["profiles"],z["exact_minimum_ce_certificates"]),(5400,180))

    def test_byte_hash_and_cross_split_denials(self):
        for data,split in [(self.dev+b"\n","dev"),(self.dev,"held"),(self.held,"dev")]:
            with self.subTest(split=split),self.assertRaisesRegex(ValueError,"SHA mismatch"):
                verify_bytes(data,split)

    def test_wrong_denominators(self):
        for change in [lambda o:o.pop(),lambda o:o[0]["results"].pop(),
                       lambda o:o[0]["results"][0].update(profiles=0),lambda o:o[0]["results"][0]["bounds"].pop()]:
            with self.subTest(change=change),self.assertRaisesRegex(ValueError,"denominator"):
                verify_bytes(self.altered(change),"dev",original=False)

    def test_wrong_identity_and_matrix(self):
        for change in [lambda o:o[0].update(v="1/3"),lambda o:o[0]["results"][0].update(alpha="1"),
                       lambda o:o[0]["results"][0]["menu"][0].append(["QBR",1]),
                       lambda o:o[0]["results"][0].update(matrixSHA256="0"*64)]:
            with self.subTest(change=change),self.assertRaises(ValueError):
                verify_bytes(self.altered(change),"dev",original=False)

    def test_gate_tampering_even_without_original_hash(self):
        def change(o):o[0]["results"][0]["gates"][0]="PASS"
        with self.assertRaisesRegex(ValueError,"classification"):
            verify_bytes(self.altered(change),"dev",original=False)

    def test_bounded_json_and_duplicate_keys(self):
        cases=[b"[NaN]",b"[Infinity]",b"[1e9999]",b"[{\"v\":0,\"v\":1}]",b"["+b"1"*65+b"]",b"["*5000+b"]"*5000,b" "*2_000_001]
        for data in cases:
            with self.subTest(prefix=data[:30]),self.assertRaises(ValueError):
                verify_bytes(data,"dev",original=False)

    def test_invalid_container_shape(self):
        changes=[lambda o:o.__setitem__(0,[]),lambda o:o[0].update(results={}),lambda o:o[0]["results"].__setitem__(0,[]),
                 lambda o:o[0]["results"][0].update(bounds={}),lambda o:o[0]["results"][0]["bounds"].__setitem__(0,[])]
        for change in changes:
            with self.subTest(change=change),self.assertRaises(ValueError):
                verify_bytes(self.altered(change),"dev",original=False)

    def test_replay_held_requires_ack(self):
        with self.assertRaisesRegex(ValueError,"acknowledgement"):
            main(["replay","--split","held","--output","not-created.json"])

class M12MathematicsTests(unittest.TestCase):
    def setUp(self):
        self.A,self.B,self.vals,self.rows,self.pure=m.game(F(1,4),F(1),3,(F(0),F(0)),False)
        self.good={"exact":True,"lo":"1/4","hi":"1/4","dual":[[0,"10/7"]],"primal":[[7,"1"]]}

    def test_endpoint_certificate(self):
        self.assertEqual(verify_certificate(self.vals,self.rows,2,self.good),F(1,4))

    def test_dual_primal_fail_closed(self):
        changes=[{"dual":[[0,"-1"]]}, {"dual":[[0,"1"],[0,"1"]]},
                 {"dual":[[9999,"1"]]}, {"dual":[[0,"100"]],"lo":"1","hi":"1"},
                 {"primal":[[7,"1/2"]]}, {"primal":[[0,"1"]]},
                 {"primal":[[7,"1"],[7,"1"]]}, {"lo":"0.25"},
                 {"exact":False},{"dual":[]},{"dual":[[0]]},{"dual":[{"0":"1"}]},{"dual":{}},{"dual":[[True,"1"]]},
                 {"primal":[[7,"1"*129]]},{"primal":[[7,"1e100"]]}, {"primal":[[7,"1/0"]]}, {"primal":[[7,1]]}]
        for c in changes:
            q=copy.deepcopy(self.good);q.update(c)
            with self.subTest(change=c),self.assertRaises(ValueError):
                verify_certificate(self.vals,self.rows,2,q)

    def test_static_ne_continuous_alpha_spot_checks(self):
        for v,alpha,cost in itertools.product((F(1,4),F(1,3),F(1,2)),(F(i,10) for i in range(11)),((F(0),F(0)),(F(1,100),F(1,50)))):
            A,B,vals,_,pure=m.game(v,alpha,3,cost,False)
            j=A.index(("fixed",1))*len(B)+B.index(("fixed",0))
            self.assertIn(j,pure)
            self.assertEqual(vals[j][2],alpha*v)

    def test_real_repo_auction_parity(self):
        class Choice:
            def __init__(self,k):self.k=k
            def choice(self,eligible):return eligible[self.k%len(eligible)]
        for v,alpha in itertools.product((F(1,4),F(1,3),F(5,6)),(F(i,4) for i in range(5))):
            mat=m.outcomes(v,alpha)
            for i,a in enumerate((F(0),v,F(1))):
                for j,b in enumerate((F(0),v)):
                    scores=[]
                    for k in (0,1):
                        r=run_auction([float(a),float(b)],kind="hybrid",alpha=float(alpha),rng=Choice(k))
                        u=float(r.allocations[0])-float(r.payments[0]);w=float(v)*float(r.allocations[1])-float(r.payments[1])
                        rev=float(sum(r.payments));soc=float(r.allocations[0])+float(v)*float(r.allocations[1])
                        scores.append((u,w,rev,soc))
                    for index,expected in enumerate(mat[i][j]):
                        self.assertAlmostEqual((scores[0][index]+scores[1][index])/2,float(expected),places=12)

if __name__=="__main__": unittest.main()
