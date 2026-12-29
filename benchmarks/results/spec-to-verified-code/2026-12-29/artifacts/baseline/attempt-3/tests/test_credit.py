import os, sys, threading, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from credit import *


def make():
    s = InMemoryStore()
    s.seed_account("A", 100)
    s.seed_account("B", 5)
    s.transaction(lambda tx: (tx.put("acl#A", ["alice"]), tx.put("acl#B", ["bob"])))
    return s


class T(unittest.TestCase):
    def test_apply_and_duplicate(self):
        s = make()
        r1 = apply_credit(s, "A", 50, "k1", "alice")
        self.assertEqual(r1.balance_after, 150)
        apply_credit(s, "A", 25, "k2", "alice")
        r2 = apply_credit(s, "A", 50, "k1", "alice")
        self.assertEqual(r2, r1)  # original result, not current balance
        self.assertEqual(s.read("acct#A")["balance"], 175)

    def test_bad_amounts(self):
        s = make()
        for a in (0, -1, 1.5, "5", None, True):
            with self.assertRaises(InvalidAmount):
                apply_credit(s, "A", a, "k", "alice")
        self.assertEqual(s.read("acct#A")["balance"], 100)

    def test_bad_ids(self):
        s = make()
        with self.assertRaises(InvalidRequest):
            apply_credit(s, "A", 1, "", "alice")
        with self.assertRaises(InvalidRequest):
            apply_credit(s, "A", 1, "k", None)

    def test_access_denied_and_no_leak(self):
        s = make()
        with self.assertRaises(AccessDenied) as e1:
            apply_credit(s, "B", 10, "k", "alice")
        with self.assertRaises(AccessDenied) as e2:
            apply_credit(s, "nope", 10, "k", "alice")
        self.assertEqual(str(e1.exception), str(e2.exception))
        self.assertNotIn("5", str(e1.exception))
        self.assertEqual(s.read("acct#B")["balance"], 5)
        self.assertIsNone(s.read("idem#alice#k"))

    def test_other_caller_cannot_replay_result(self):
        s = make()
        apply_credit(s, "A", 10, "k", "alice")
        s.transaction(lambda tx: tx.put("acl#A", ["alice"]))
        with self.assertRaises(AccessDenied):
            apply_credit(s, "A", 10, "k", "mallory")

    def test_conflicting_key(self):
        s = make()
        apply_credit(s, "A", 10, "k", "alice")
        with self.assertRaises(IdempotencyConflict):
            apply_credit(s, "A", 11, "k", "alice")
        self.assertEqual(s.read("acct#A")["balance"], 110)

    def test_concurrent_same_key(self):
        s = make()
        out, errs = [], []
        def w():
            try: out.append(apply_credit(s, "A", 10, "k", "alice"))
            except Exception as e: errs.append(e)
        ts = [threading.Thread(target=w) for _ in range(20)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(errs, [])
        self.assertEqual(len(set(out)), 1)
        self.assertEqual(s.read("acct#A")["balance"], 110)

    def test_crash_after_commit_then_retry(self):
        s = make()
        apply_credit(s, "A", 10, "k", "alice")  # committed; response "lost"
        r = apply_credit(s, "A", 10, "k", "alice")
        self.assertEqual(r.balance_after, 110)
        self.assertEqual(s.read("acct#A")["balance"], 110)

    def test_failure_inside_tx_is_atomic(self):
        s = make()
        def boom(tx):
            tx.put("acct#A", {"balance": 999}); raise RuntimeError("x")
        with self.assertRaises(RuntimeError):
            s.transaction(boom)
        self.assertEqual(s.read("acct#A")["balance"], 100)

    def test_rollback(self):
        s = make()
        apply_credit(s, "A", 40, "k", "alice")
        r = rollback_credit(s, "A", "k", "alice")
        self.assertTrue(r.rolled_back)
        self.assertEqual(s.read("acct#A")["balance"], 100)
        rollback_credit(s, "A", "k", "alice")  # idempotent
        self.assertEqual(s.read("acct#A")["balance"], 100)
        apply_credit(s, "A", 40, "k", "alice")  # replay must not re-credit
        self.assertEqual(s.read("acct#A")["balance"], 100)

    def test_rollback_errors(self):
        s = make()
        with self.assertRaises(RollbackNotFound):
            rollback_credit(s, "A", "missing", "alice")
        with self.assertRaises(AccessDenied):
            rollback_credit(s, "A", "k", "bob")
        apply_credit(s, "A", 40, "k", "alice")
        s.transaction(lambda tx: tx.put("acct#A", {"balance": 10}))
        with self.assertRaises(InsufficientBalance):
            rollback_credit(s, "A", "k", "alice")
        self.assertEqual(s.read("acct#A")["balance"], 10)


if __name__ == "__main__":
    unittest.main()
