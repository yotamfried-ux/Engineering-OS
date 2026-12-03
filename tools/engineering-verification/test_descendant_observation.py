import unittest

from descendant_observation import ObservationBlocked, parse_tree, process_start


class DescendantObservationTest(unittest.TestCase):
    def setUp(self):
        self.rows = "\n".join((
            "PID PPID COMMAND",
            "40 4 /sbin/docker-init -- python -IB /fixture/descendant_worker.py parent",
            "41 40 python -IB /fixture/descendant_worker.py parent",
            "42 41 /usr/bin/python -IB /fixture/descendant_worker.py child",
            "43 42 /usr/bin/python -IB /fixture/descendant_worker.py grandchild",
        ))

    def test_exact_observed_process_chain(self):
        self.assertEqual(parse_tree(self.rows, 40),
                         {"init": 40, "parent": 41, "child": 42, "grandchild": 43})

    def test_missing_or_misattributed_child_blocks(self):
        for changed in (self.rows.replace("43 42", "43 40"),
                        "\n".join(self.rows.splitlines()[:-1]),
                        self.rows+"\n44 42 /usr/bin/python -IB /fixture/descendant_worker.py grandchild"):
            with self.subTest(changed=changed), self.assertRaisesRegex(ObservationBlocked, "PROCESS_TREE_UNVERIFIED"):
                parse_tree(changed, 40)

    def test_process_identity_with_parenthesis_in_comm(self):
        fields = ["S"] + ["0"] * 18 + ["12345"] + ["0"] * 4
        self.assertEqual(process_start("42 (a)b) " + " ".join(fields)), 12345)


if __name__ == "__main__":
    unittest.main()
