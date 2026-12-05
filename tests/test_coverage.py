"""Source-count regression cases; standard library only."""
import tempfile
import unittest
from pathlib import Path

from coverage_check import compare, parse_count
from audit_takeoff import reconcile


class CoverageTest(unittest.TestCase):
    def test_omission_shared_by_bom_and_ledger(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ev, prices, bom = (root / f for f in ("evidence.csv", "catalog.csv", "bom.csv"))
            ev.write_text("item,instance,sheet,location\nD,id-1,P1,A1\n")
            prices.write_text("item,unit_price\nD,12\n")
            bom.write_text("item,quantity,unit_price,extended\nD,1,12,12\n")
            self.assertEqual(reconcile(ev, prices, bom)["issues"], [])
            self.assertEqual(compare(parse_count("sheet,item,quantity\nP1,D,2"), ev),
                             ["P1/D: independent count 2; ledger 1"])
            self.assertEqual(compare(parse_count("sheet,item,quantity\nP1,D,1"), ev), [])

    def test_repeated_or_malformed_source_rows(self):
        for body in ["P,D,1\nP,D,1", "P,D,-1", "P,D,", "", "P,D,2,extra"]:
            with self.subTest(body=body), self.assertRaises(ValueError):
                parse_count("sheet,item,quantity\n" + body)


if __name__ == "__main__":
    unittest.main()
