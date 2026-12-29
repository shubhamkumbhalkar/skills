import os
import random
import sys
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from credit import (AccessDenied, CreditError, IdempotencyKeyReuse,  # noqa: E402
                    InvalidRequest, apply_credit, balance_of, grant_access,
                    reverse_credit)
from memstore import MemoryStore, StorageUnavailable  # noqa: E402

CASES = 1000


def make_store():
    s = MemoryStore()
    grant_access(s, "alice", "A1")
    grant_access(s, "bob", "B1")
    return s


class Invalid(unittest.TestCase):
    def test_F1_zero_and_negative_rejected(self):
        s = make_store()
        for amt in (0, -1, -10**9):
            with self.assertRaises(InvalidRequest):
                apply_credit(s, "alice", "A1", amt, "k1")
        self.assertEqual(balance_of(s, "alice", "A1"), 0)

    def test_F2_non_int_and_bool_and_huge_rejected(self):
        s = make_store()
        for amt in (1.5, "5", None, True, 10**13):
            with self.assertRaises(InvalidRequest):
                apply_credit(s, "alice", "A1", amt, "k1")

    def test_F3_bad_key_rejected(self):
        s = make_store()
        for key in ("", None, 5, "x" * 129, "a b\n"):
            with self.assertRaises(InvalidRequest):
                apply_credit(s, "alice", "A1", 5, key)

    def test_P5_random_nonpositive_never_changes_state(self):
        rnd = random.Random(1)
        s = make_store()
        for i in range(CASES):
            with self.assertRaises(InvalidRequest):
                apply_credit(s, "alice", "A1", -rnd.randint(0, 10**6), f"k{i}")
        self.assertEqual(balance_of(s, "alice", "A1"), 0)


class Auth(unittest.TestCase):
    def test_F4_caller_without_access_denied_no_write(self):
        s = make_store()
        with self.assertRaises(AccessDenied):
            apply_credit(s, "alice", "B1", 100, "k1")
        self.assertEqual(balance_of(s, "bob", "B1"), 0)

    def test_P6_unknown_account_indistinguishable_from_forbidden(self):
        s = make_store()
        errs = []
        for acct in ("B1", "NOPE"):
            with self.assertRaises(AccessDenied) as cm:
                apply_credit(s, "alice", acct, 100, "k1")
            errs.append(str(cm.exception).replace(acct, "<acct>"))
        self.assertEqual(errs[0], errs[1])

    def test_P7_balance_not_in_error_or_foreign_read(self):
        s = make_store()
        apply_credit(s, "bob", "B1", 987654, "kb")
        with self.assertRaises(AccessDenied) as cm:
            apply_credit(s, "alice", "B1", 5, "ka")
        self.assertNotIn("987654", str(cm.exception))
        with self.assertRaises(AccessDenied):
            balance_of(s, "alice", "B1")

    def test_F5_duplicate_key_by_unauthorized_caller_leaks_nothing(self):
        s = make_store()
        apply_credit(s, "bob", "B1", 777, "shared")
        with self.assertRaises(AccessDenied) as cm:
            apply_credit(s, "alice", "B1", 777, "shared")
        self.assertNotIn("777", str(cm.exception))

    def test_F6_revoked_access_blocks_replay(self):
        s = make_store()
        apply_credit(s, "alice", "A1", 5, "k1")
        s.seed(("acl", "alice", "A1"), False)
        with self.assertRaises(AccessDenied):
            apply_credit(s, "alice", "A1", 5, "k1")

    def test_P8_same_key_different_callers_independent(self):
        s = make_store()
        grant_access(s, "carol", "A1")
        r1 = apply_credit(s, "alice", "A1", 10, "same")
        r2 = apply_credit(s, "carol", "A1", 20, "same")
        self.assertEqual(balance_of(s, "alice", "A1"), 30)
        self.assertNotEqual(r1, r2)


class Idempotency(unittest.TestCase):
    def test_P1_apply_once_and_P2_same_result(self):
        s = make_store()
        r1 = apply_credit(s, "alice", "A1", 250, "k1")
        r2 = apply_credit(s, "alice", "A1", 250, "k1")
        self.assertEqual(r1, r2)
        self.assertEqual(balance_of(s, "alice", "A1"), 250)

    def test_P2_replay_returns_original_balance_after_later_credits(self):
        s = make_store()
        r1 = apply_credit(s, "alice", "A1", 100, "k1")
        apply_credit(s, "alice", "A1", 50, "k2")
        self.assertEqual(apply_credit(s, "alice", "A1", 100, "k1"), r1)
        self.assertEqual(r1.balance_after, 100)

    def test_F7_key_reuse_with_different_params_rejected(self):
        s = make_store()
        grant_access(s, "alice", "A2")
        apply_credit(s, "alice", "A1", 100, "k1")
        with self.assertRaises(IdempotencyKeyReuse):
            apply_credit(s, "alice", "A1", 101, "k1")
        with self.assertRaises(IdempotencyKeyReuse):
            apply_credit(s, "alice", "A2", 100, "k1")
        self.assertEqual(balance_of(s, "alice", "A1"), 100)

    def test_P3_balance_equals_sum_of_distinct_keys(self):
        rnd = random.Random(2)
        for _ in range(CASES):
            s = make_store()
            applied = {}
            for _ in range(rnd.randint(1, 8)):
                k = f"k{rnd.randint(0, 3)}"
                amt = applied.get(k) or rnd.randint(1, 1000)
                apply_credit(s, "alice", "A1", amt, k)
                applied[k] = amt
            self.assertEqual(balance_of(s, "alice", "A1"), sum(applied.values()))

    def test_P4_balance_monotonic_without_reversal(self):
        s = make_store()
        prev = 0
        for i in range(CASES):
            apply_credit(s, "alice", "A1", 7, f"k{i % 40}")
            cur = balance_of(s, "alice", "A1")
            self.assertGreaterEqual(cur, prev)
            prev = cur


class Faults(unittest.TestCase):
    def test_F8_crash_after_commit_retry_returns_original(self):
        s = make_store()
        s.crash_after_commit = 1
        with self.assertRaises(StorageUnavailable):
            apply_credit(s, "alice", "A1", 40, "k1")
        r = apply_credit(s, "alice", "A1", 40, "k1")
        self.assertEqual(r.amount_cents, 40)
        self.assertEqual(balance_of(s, "alice", "A1"), 40)

    def test_F9_crash_before_commit_retry_applies_once(self):
        s = make_store()
        s.crash_before_commit = 1
        with self.assertRaises(StorageUnavailable):
            apply_credit(s, "alice", "A1", 40, "k1")
        self.assertEqual(balance_of(s, "alice", "A1"), 0)
        apply_credit(s, "alice", "A1", 40, "k1")
        self.assertEqual(balance_of(s, "alice", "A1"), 40)

    def test_P9_simulation_random_faults_match_model(self):
        for seed in range(CASES):
            rnd = random.Random(seed)
            s = make_store()
            model = {}
            for _ in range(rnd.randint(1, 15)):
                k = f"k{rnd.randint(0, 4)}"
                amt = model.get(k) or rnd.randint(1, 500)
                fault = rnd.choice(["none", "none", "before", "after"])
                if fault == "before":
                    s.crash_before_commit = 1
                elif fault == "after":
                    s.crash_after_commit = 1
                try:
                    apply_credit(s, "alice", "A1", amt, k)
                    model[k] = amt
                except StorageUnavailable:
                    if fault == "after":
                        model[k] = amt
                finally:
                    s.crash_before_commit = s.crash_after_commit = 0
                self.assertEqual(balance_of(s, "alice", "A1"), sum(model.values()))

    def test_F10_concurrent_same_key_applies_once(self):
        for round_ in range(50):
            s = make_store()
            n = 16
            barrier = threading.Barrier(n)
            results, errors = [], []

            def work():
                barrier.wait()
                try:
                    results.append(apply_credit(s, "alice", "A1", 30, "k1"))
                except Exception as e:  # noqa: BLE001
                    errors.append(e)

            ts = [threading.Thread(target=work) for _ in range(n)]
            [t.start() for t in ts]
            [t.join() for t in ts]
            self.assertEqual(errors, [])
            self.assertEqual(len(set(results)), 1)
            self.assertEqual(balance_of(s, "alice", "A1"), 30)

    def test_F11_concurrent_distinct_keys_no_lost_update(self):
        s = make_store()
        n = 32
        barrier = threading.Barrier(n)

        def work(i):
            barrier.wait()
            apply_credit(s, "alice", "A1", i + 1, f"k{i}")

        ts = [threading.Thread(target=work, args=(i,)) for i in range(n)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(balance_of(s, "alice", "A1"), sum(range(1, n + 1)))


class Rollback(unittest.TestCase):
    def test_P10_reverse_restores_balance_and_is_idempotent(self):
        s = make_store()
        apply_credit(s, "alice", "A1", 100, "k0")
        r = apply_credit(s, "alice", "A1", 60, "k1")
        reverse_credit(s, "alice", "A1", "k1")
        reverse_credit(s, "alice", "A1", "k1")
        self.assertEqual(balance_of(s, "alice", "A1"), 100)
        self.assertEqual(apply_credit(s, "alice", "A1", 60, "k1"), r)
        self.assertEqual(balance_of(s, "alice", "A1"), 100)

    def test_F12_reverse_unknown_key_and_unauthorized(self):
        s = make_store()
        with self.assertRaises(CreditError):
            reverse_credit(s, "alice", "A1", "missing")
        apply_credit(s, "bob", "B1", 5, "k1")
        with self.assertRaises(AccessDenied):
            reverse_credit(s, "alice", "B1", "k1")
        self.assertEqual(balance_of(s, "bob", "B1"), 5)


if __name__ == "__main__":
    unittest.main()
