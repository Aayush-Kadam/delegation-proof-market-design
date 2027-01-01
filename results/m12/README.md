# M12 strategic algorithm-choice meta-game — private candidate, negative result

The original APEX2/M11 baseline remains unchanged. M12 studies a different, restricted deterministic expected-payoff finite normal form with stage-0 simultaneous fixed or learning-algorithm commitment, no overbids, resource costs per update event, and fair ties. It is not a general learner-robust mechanism claim, actual auction study, or original M9/M11 holdout completion. Details, constraints and all negative outcomes are in preregister.md and private_result.md.

The frozen runner and raw dev/held receipts are byte-identical to the pre-existing private research notes; this candidate adds the separately reviewed exact rational primal/dual CE certificate checker and tests. Reconstructs all payoff matrices and verifies every exact lower-bound dual and feasible upper-bound primal certificate. SciPy LP proposes witnesses only; exact Fractions provide the certificate checks. The previously opened new M12 held cohort includes QBR; its preserved 12 cells are not the original unopened historical holdout. No new holdout was run in this source integration. Original M11 CI/testing paths are untouched; tests_m12 is intentionally separate.

Install optional dependency with the original requirements lock plus requirements-m12-lock.txt, specifying SciPy 1.17.0. Actual private integration used Python 3.12.16, NumPy 2.1.3 from original requirements-lock.txt and SciPy 1.17.0; original experiment used NumPy 2.3.5/SciPy 1.17.0. Exact verifier does not refit or generate fresh LP witnesses when verifying receipts.

Source checkout commands:
  python -m pip install -r requirements-m12-lock.txt
  PYTHONPATH=src M12_EVIDENCE_DIR=results/m12 python -B -m unittest discover -v -s tests_m12 -p test_m12_certificate.py
  PYTHONPATH=src python -B -m delegation_market.m12_certificate verify --split dev --input results/m12/dev_exact_receipts.json
  PYTHONPATH=src python -B -m delegation_market.m12_certificate verify --split held --input results/m12/held_exact_receipts.json

If repeating new M12 synthetic held cells from scratch, runner requires explicit acknowledgement: replay --split held --ack-new-held --output <new private nonexisting path>, never overwrites stored evidence. Original historical holdout remains unopened. No empirical claims, no real-world auction execution, no financial transaction or advice. This is a private engineering candidate, not publication or repository release.
