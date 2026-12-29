import random, threading, unittest
from helpers import *
from credit import (AccessDenied, DependencyError, IdempotencyConflict,
                    InvalidRequest, ServiceDisabled, CreditError)

SEED = 20240601


class TestProperties(unittest.TestCase):
    def test_P1_replay_returns_original_result_and_applies_once(self):
        svc, st = make()
        r1 = svc.apply_credit("alice", "acct-1", 25, "k1")
        r2 = svc.apply_credit("alice", "acct-1", 25, "k1")
        self.assertEqual(r1, r2)
        self.assertEqual(balance(st, "acct-1"), 125)
        self.assertEqual(r1.balance_after, 125)

    def test_P1b_replay_result_is_original_even_after_later_credits(self):
        svc, st = make()
        r1 = svc.apply_credit("alice", "acct-1", 25, "k1")
        svc.apply_credit("alice", "acct-1", 10, "k2")
        self.assertEqual(svc.apply_credit("alice", "acct-1", 25, "k1"), r1)
        self.assertEqual(balance(st, "acct-1"), 135)

    def test_P2_balance_equals_initial_plus_sum_of_distinct_keys_1000_cases(self):
        rng = random.Random(SEED)
        for case in range(1000):
            svc, st = make({"acct-1": rng.randint(0, 10**6)})
            start = balance(st, "acct-1")
            applied = {}
            for _ in range(rng.randint(0, 12)):
                k = f"k{rng.randint(0, 5)}"
                amt = applied.get(k) or rng.randint(1, 10**6)
                svc.apply_credit("alice", "acct-1", amt, k)
                applied[k] = amt
            self.assertEqual(balance(st, "acct-1"), start + sum(applied.values()), case)

    def test_P3_non_positive_or_non_int_amounts_rejected_1000_cases(self):
        rng = random.Random(SEED)
        bad = [0, -1, True, False, 1.5, "5", None, 10**12 + 1]
        for case in range(1000):
            svc, st = make()
            amt = rng.choice(bad) if rng.random() < .3 else -rng.randint(0, 10**9)
            with self.assertRaises(InvalidRequest):
                svc.apply_credit("alice", "acct-1", amt, f"k{case}")
            self.assertEqual(balance(st, "acct-1"), 100)

    def test_P4_unauthorized_never_mutates_and_never_leaks_1000_cases(self):
        rng = random.Random(SEED)
        for case in range(1000):
            secret = rng.randint(10**7, 10**8)
            svc, st = make({"acct-1": 1, "acct-2": secret})
            caller = rng.choice(["alice", "mallory", ""])
            with self.assertRaises(AccessDenied) as cm:
                svc.apply_credit(caller, "acct-2", rng.randint(1, 99), "k")
            self.assertNotIn(str(secret), str(cm.exception) + repr(cm.exception.args))
            self.assertEqual(balance(st, "acct-2"), secret)
            self.assertIsNone(st.read("idem:acct-2:k"))

    def test_P5_other_accounts_untouched(self):
        svc, st = make()
        svc.apply_credit("alice", "acct-1", 7, "k")
        self.assertEqual(balance(st, "acct-2"), 500)

    def test_P6_balance_monotonic_1000_cases(self):
        rng = random.Random(SEED)
        svc, st = make()
        last = 100
        for i in range(1000):
            try:
                svc.apply_credit("alice", "acct-1", rng.randint(-5, 50), f"k{rng.randint(0, 300)}")
            except CreditError:
                pass
            cur = balance(st, "acct-1")
            self.assertGreaterEqual(cur, last)
            last = cur

    def test_P7_result_contains_only_own_account(self):
        svc, _ = make()
        r = svc.apply_credit("alice", "acct-1", 5, "k")
        self.assertEqual(r.account_id, "acct-1")
        self.assertEqual(r.amount, 5)
        self.assertEqual(r.idempotency_key, "k")

    def test_P8_key_scoped_per_account(self):
        svc, st = make()
        svc.apply_credit("both", "acct-1", 5, "k")
        svc.apply_credit("both", "acct-2", 5, "k")
        self.assertEqual((balance(st, "acct-1"), balance(st, "acct-2")), (105, 505))


class TestFailureModes(unittest.TestCase):
    def test_F1_same_key_different_amount_conflicts(self):
        svc, st = make()
        svc.apply_credit("alice", "acct-1", 5, "k")
        with self.assertRaises(IdempotencyConflict):
            svc.apply_credit("alice", "acct-1", 6, "k")
        self.assertEqual(balance(st, "acct-1"), 105)

    def test_F2_concurrent_same_key_applies_once(self):
        svc, st = make()
        out, errs = [], []
        barrier = threading.Barrier(16)
        def w():
            barrier.wait()
            try:
                out.append(svc.apply_credit("alice", "acct-1", 10, "same"))
            except Exception as e:  # noqa
                errs.append(e)
        ts = [threading.Thread(target=w) for _ in range(16)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(errs, [])
        self.assertEqual(len(set(out)), 1)
        self.assertEqual(balance(st, "acct-1"), 110)

    def test_F3_concurrent_distinct_keys_no_lost_update(self):
        svc, st = make()
        def w(i):
            for j in range(50):
                svc.apply_credit("alice", "acct-1", 1, f"k{i}-{j}")
        ts = [threading.Thread(target=w, args=(i,)) for i in range(8)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(balance(st, "acct-1"), 100 + 400)

    def test_F4_crash_after_commit_then_retry_returns_original(self):
        svc, st = make(store_cls=CrashAfterCommit)
        st.armed = 1
        with self.assertRaises(DependencyError):
            svc.apply_credit("alice", "acct-1", 10, "k")
        self.assertEqual(balance(st, "acct-1"), 110)  # committed
        r = svc.apply_credit("alice", "acct-1", 10, "k")
        self.assertEqual(r.balance_after, 110)
        self.assertEqual(balance(st, "acct-1"), 110)

    def test_F5_failure_before_commit_is_atomic_and_retry_applies_once(self):
        svc, st = make(store_cls=CrashBeforeCommit)
        st.armed = 1
        with self.assertRaises(DependencyError):
            svc.apply_credit("alice", "acct-1", 10, "k")
        self.assertEqual(balance(st, "acct-1"), 100)
        self.assertIsNone(st.read("idem:acct-1:k"))
        svc.apply_credit("alice", "acct-1", 10, "k")
        svc.apply_credit("alice", "acct-1", 10, "k")
        self.assertEqual(balance(st, "acct-1"), 110)

    def test_F6_unauthorized_replay_of_anothers_key_denied_no_result_leak(self):
        svc, _ = make()
        svc.apply_credit("alice", "acct-1", 10, "k")
        with self.assertRaises(AccessDenied):
            svc.apply_credit("bob", "acct-1", 10, "k")

    def test_F7_unknown_account_looks_like_access_denied(self):
        svc, _ = make()
        with self.assertRaises(AccessDenied):
            svc.apply_credit("alice", "nope", 1, "k")
        authorized_but_missing, _ = make({"acct-2": 1})
        with self.assertRaises(CreditError):
            authorized_but_missing.apply_credit("alice", "acct-1", 1, "k")

    def test_F8_bad_key_and_ids_rejected(self):
        svc, st = make()
        for key in ["", " ", None, 5, "x" * 129, "bad\nkey", "a:b"]:
            with self.assertRaises(InvalidRequest, msg=repr(key)):
                svc.apply_credit("alice", "acct-1", 1, key)
        for acct in ["", None, 3]:
            with self.assertRaises(InvalidRequest):
                svc.apply_credit("alice", acct, 1, "k")
        for caller in ["", None, 7]:  # contract: unauthenticated -> AccessDenied
            with self.assertRaises(AccessDenied):
                svc.apply_credit(caller, "acct-1", 1, "k")
        self.assertEqual(balance(st, "acct-1"), 100)

    def test_F9_max_amount_boundary(self):
        svc, st = make()
        svc.apply_credit("alice", "acct-1", 10**12, "k")
        self.assertEqual(balance(st, "acct-1"), 100 + 10**12)

    def test_F10_authorizer_failure_fails_closed(self):
        store = InMemoryStore({"balance:acct-1": 1})
        from credit import CreditService
        def boom(c, a): raise RuntimeError("acl down")
        with self.assertRaises(DependencyError):
            CreditService(store, boom).apply_credit("alice", "acct-1", 1, "k")
        self.assertEqual(store.read("balance:acct-1"), 1)

    def test_F11_kill_switch_rolls_back_to_disabled_without_state_change(self):
        svc, st = make(enabled=lambda: False)
        with self.assertRaises(ServiceDisabled):
            svc.apply_credit("alice", "acct-1", 1, "k")
        self.assertEqual(balance(st, "acct-1"), 100)

    def test_F12_corrupt_balance_raises_dependency_error_no_write(self):
        svc, st = make({"acct-1": "oops"})
        with self.assertRaises(DependencyError):
            svc.apply_credit("alice", "acct-1", 1, "k")
        self.assertEqual(balance(st, "acct-1"), "oops")


if __name__ == "__main__":
    unittest.main()
