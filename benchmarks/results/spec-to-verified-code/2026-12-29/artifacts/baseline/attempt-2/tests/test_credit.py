import os, sys, threading, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from credit import *


def make():
    s = InMemoryStore()
    s.transaction(lambda tx: (
        tx.put("acct:A", {"balance": 100, "owners": ["alice"]}),
        tx.put("acct:B", {"balance": 5000, "owners": ["bob"]})))
    return s


class T(unittest.TestCase):
    def test_apply(self):
        s = make()
        r = apply_credit(s, "A", 50, "k1", "alice")
        self.assertEqual((r.balance_after, r.replayed), (150, False))
        self.assertEqual(s.get("acct:A")["balance"], 150)

    def test_duplicate_returns_original(self):
        s = make()
        apply_credit(s, "A", 50, "k1", "alice")
        apply_credit(s, "A", 7, "k2", "alice")
        r = apply_credit(s, "A", 50, "k1", "alice")
        self.assertEqual((r.balance_after, r.replayed), (150, True))
        self.assertEqual(s.get("acct:A")["balance"], 157)

    def test_conflicting_reuse(self):
        s = make()
        apply_credit(s, "A", 50, "k1", "alice")
        with self.assertRaises(IdempotencyConflict):
            apply_credit(s, "A", 51, "k1", "alice")
        self.assertEqual(s.get("acct:A")["balance"], 150)

    def test_bad_amounts(self):
        s = make()
        for a in (0, -1, 1.5, "5", None, True):
            with self.assertRaises(InvalidAmount):
                apply_credit(s, "A", a, "k", "alice")
        self.assertEqual(s.get("acct:A")["balance"], 100)

    def test_bad_ids(self):
        s = make()
        with self.assertRaises(InvalidRequest):
            apply_credit(s, "A", 1, "", "alice")
        with self.assertRaises(InvalidRequest):
            apply_credit(s, "A", 1, "k", "")

    def test_access_denied_no_leak(self):
        s = make()
        with self.assertRaises(AccessDenied) as e1:
            apply_credit(s, "B", 10, "k", "alice")
        with self.assertRaises(AccountNotFound) as e2:
            apply_credit(s, "missing", 10, "k", "alice")
        self.assertEqual(str(e1.exception), str(e2.exception))
        self.assertNotIn("5000", str(e1.exception))
        self.assertEqual(s.get("acct:B")["balance"], 5000)
        self.assertIsNone(s.get("idem:B:k"))

    def test_replay_denied_for_other_caller(self):
        s = make()
        apply_credit(s, "A", 50, "k1", "alice")
        with self.assertRaises(AccessDenied):
            apply_credit(s, "A", 50, "k1", "bob")

    def test_concurrent_same_key_applies_once(self):
        s = make()
        out, errs = [], []
        def w():
            try: out.append(apply_credit(s, "A", 10, "k", "alice"))
            except Exception as e: errs.append(e)
        ts = [threading.Thread(target=w) for _ in range(32)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(errs, [])
        self.assertEqual(s.get("acct:A")["balance"], 110)
        self.assertEqual(sum(not r.replayed for r in out), 1)
        self.assertEqual({r.balance_after for r in out}, {110})

    def test_crash_before_commit_leaves_nothing(self):
        s = make()
        orig = s.transaction
        def boom(fn):
            def f(tx):
                fn(tx); raise RuntimeError("crash")
            return orig(f)
        s.transaction = boom
        with self.assertRaises(RuntimeError):
            apply_credit(s, "A", 10, "k", "alice")
        s.transaction = orig
        self.assertEqual(s.get("acct:A")["balance"], 100)
        self.assertIsNone(s.get("idem:A:k"))
        self.assertEqual(apply_credit(s, "A", 10, "k", "alice").balance_after, 110)

    def test_crash_after_commit_retry_replays(self):
        s = make()
        orig = s.transaction
        def lose_response(fn):
            orig(fn); raise TimeoutError("response lost")
        s.transaction = lose_response
        with self.assertRaises(TimeoutError):
            apply_credit(s, "A", 10, "k", "alice")
        s.transaction = orig
        r = apply_credit(s, "A", 10, "k", "alice")
        self.assertTrue(r.replayed)
        self.assertEqual(s.get("acct:A")["balance"], 110)

    def test_reverse(self):
        s = make()
        apply_credit(s, "A", 50, "k1", "alice")
        self.assertEqual(reverse_credit(s, "A", "k1", "alice"), 100)
        with self.assertRaises(AlreadyReversed):
            reverse_credit(s, "A", "k1", "alice")
        # key stays consumed: no re-credit
        self.assertTrue(apply_credit(s, "A", 50, "k1", "alice").replayed)
        self.assertEqual(s.get("acct:A")["balance"], 100)

    def test_reverse_errors(self):
        s = make()
        with self.assertRaises(NotFound):
            reverse_credit(s, "A", "nope", "alice")
        apply_credit(s, "A", 50, "k1", "alice")
        with self.assertRaises(AccessDenied):
            reverse_credit(s, "A", "k1", "bob")
        self.assertEqual(s.get("acct:A")["balance"], 150)


if __name__ == "__main__":
    unittest.main()
