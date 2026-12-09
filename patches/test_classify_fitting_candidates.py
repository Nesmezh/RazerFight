import unittest
from classify_fitting_candidates import classify


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.names = [f"node_{i}" for i in range(69)]
        self.audit = {"native_order_candidate":{"general_names":self.names}}
        self.rows = [{"name":n, "index":-1 if i == 0 else i*2}
                     for i,n in enumerate(reversed(self.names))]

    def report(self, *rows, **kwargs):
        return classify(self.audit, {"kind":"bounded_list_discovery",
            "candidates":[{"kind":"runtime_candidate","list":hex(i+4096),"rows":r}
                          for i,r in enumerate(rows)], **kwargs})

    def test_exact_membership_ignores_order_and_indices(self):
        r=self.report(self.rows)
        self.assertEqual(r["exact_membership_count"],1)
        self.assertEqual(r["candidates"][0]["rows"],self.rows)
        self.assertFalse(r["certified_snapshot"])
        self.assertFalse(r["candidates"][0]["timing_verified"])

    def test_duplicate_replaces_missing_name(self):
        rows=[dict(r) for r in self.rows]
        rows[0]["name"]=rows[1]["name"]
        r=self.report(rows)["candidates"][0]
        self.assertEqual(r["matching_name_count"],68)
        self.assertFalse(r["exact_name_membership"])
        self.assertEqual(r["missing_names"],[self.names[-1]])
        self.assertEqual(r["duplicate_names"],[self.names[-2]])

    def test_multiple_matches_remain_unresolved(self):
        r=self.report(self.rows,self.rows)
        self.assertEqual(r["exact_membership_count"],2)
        self.assertFalse(r["certified_snapshot"])

    def test_partial_scan_is_explicit(self):
        self.assertTrue(self.report(scanned_bytes=1,eligible_bytes=2)["scan_truncated"])
        self.assertTrue(self.report(hit_limit=True)["scan_truncated"])

    def test_no_candidates_is_not_snapshot(self):
        r=self.report()
        self.assertEqual(r["candidate_count"],0)
        self.assertFalse(r["certified_snapshot"])

    def test_invalid_index_is_rejected(self):
        rows=[dict(r) for r in self.rows]; rows[0]["index"]=True
        with self.assertRaises(ValueError):
            self.report(rows)


if __name__ == "__main__":
    unittest.main()
