"""Optional M13 native regression tests; no comparative held cases executed."""
import hashlib
import tempfile
import unittest
from pathlib import Path

from delegation_market import m13_candidate as candidate
from delegation_market import m13_independent_oracle as oracle
from delegation_market import m13_launcher as launcher


class M13NativeTests(unittest.TestCase):
    def test_frozen_source_identity(self):
        expected = (
            (candidate, "d1cc75da902ec38a840eebddd97e85e3ee95f20bedd8f8dad78eeb195ae3b83c"),
            (oracle, "e1e702a331309dbfde3e04da32e1b5e39ebbaad9ef9c6c4dbe31740cb66a901b"),
            (launcher, "22cd289d49afa8bfacdb14387dae47fe1aed483eef79af0adcd4bbc1faf2b94f"),
        )
        for module, sha in expected:
            with self.subTest(module=module.__name__):
                self.assertEqual(hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest(), sha)

    def test_frozen_development_controls_only(self):
        # These are the 17 original synthetic controls, never held roster trials.
        receipts = launcher.controls()
        self.assertEqual(len(receipts), 17)
        for name, receipt in receipts.items():
            with self.subTest(name=name):
                self.assertIs(receipt["pass"], True)

    def test_split_metadata_only(self):
        # Read roster definitions, not outcomes; never call evaluate on held.
        dev, held = launcher.roster("dev"), launcher.roster("held")
        self.assertEqual(len(set(dev)), 36)
        self.assertEqual(len(set(held)), 18)
        self.assertEqual(len(dev), 36)
        self.assertEqual(len(held), 18)
        self.assertTrue(set(dev).isdisjoint(held))
        self.assertTrue({v for v, _, _, _ in dev}.isdisjoint(v for v, _, _, _ in held))
        self.assertTrue({p for _, _, _, pp in dev for p in pp}.isdisjoint(
            p for _, _, _, pp in held for p in pp))

    def test_wrong_held_authority_cannot_create_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "must-not-exist.jsonl"
            with self.assertRaisesRegex(ValueError, "missing split authorization"):
                launcher.main(["--split", "held", "--authority", "reviewed-m13-development",
                               "--output", str(dest)])
            self.assertFalse(dest.exists())

    def test_existing_development_receipt_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "existing.jsonl"
            prior = b"existing receipt\n"
            dest.write_bytes(prior)
            with self.assertRaises(FileExistsError):
                launcher.main(["--split", "dev", "--authority", "reviewed-m13-development",
                               "--output", str(dest)])
            self.assertEqual(dest.read_bytes(), prior)


if __name__ == "__main__":
    unittest.main()
