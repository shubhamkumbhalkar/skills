"""Tests name the property (P) or failure mode (F) they cover. See VERIFICATION.md."""
import logging
import random
import threading
import unittest

from credits import (AccessDenied, AccountNotFound, BalanceLimitExceeded, CreditError,
                     CreditsDisabled, IdempotencyConflict, InvalidRequest,
                     StorageUnavailable, StorageError, TransactionConflict, apply_credit)
from credits.service import MAX_AMOUNT, MAX_BALANCE
from helpers import FaultyStore, cfg, make_store

DOCUMENTED = (InvalidRequest, AccessDenied, AccountNotFound, IdempotencyConflict,
              BalanceLimitExceeded, StorageUnavailable, CreditsDisabled)
CASES = 1000


def credit(store, amount=10, key="k1", acct="A1", caller="alice", config=None):
    return apply_credit(store, acct, amount, key, caller, config or cfg())


class TestApplyOnce(unittest.TestCase):
    def test_P1_single_apply_adds_amount(self):
        s = make_store()
        r = credit(s, 25)
        self.assertEqual((r.account_id, r.amount, r.balance_after, r.replayed), ("A1", 25, 125, False))
        self.assertEqual(s.peek("acct:A1")["balance"], 125)

    def test_P1_repeat_same_key_applies_once_and_returns_original(self):
        s = make_store()
        first = credit(s, 25)
        for _ in range(5):
            again = credit(s, 25)
            self.assertEqual(again, first)
            self.assertTrue(again.replayed)
        self.assertEqual(s.peek("acct:A1")["balance"], 125)

    def test_P2_duplicate_returns_original_not_current_balance(self):
        s = make_store()
        first = credit(s, 25, key="a")
        credit(s, 7, key="b")
        dup = credit(s, 25, key="a")
        self.assertEqual(dup.balance_after, first.balance_after)
        self.assertEqual(s.peek("acct:A1")["balance"], 132)

    def test_P3_model_invariant_random_sequences(self):
        rng = random.Random(1234)
        for case in range(CASES):
            s = make_store({"A1": 50, "A2": 70}, {"A1": ["alice"], "A2": ["alice", "bob"]})
            model, seen = {"A1": 50, "A2": 70}, {}
            for _ in range(rng.randint(1, 12)):
                acct = rng.choice(["A1", "A2"])
                key = f"k{rng.randint(0, 4)}"
                amount = rng.randint(1, 1000)
                try:
                    r = apply_credit(s, acct, amount, key, "alice", cfg())
                except IdempotencyConflict:
                    self.assertIn((acct, key), seen)
                    self.assertNotEqual(seen[(acct, key)][0], amount)
                    continue
                if (acct, key) in seen:
                    self.assertEqual(r, seen[(acct, key)][1])
                else:
                    model[acct] += amount
                    seen[(acct, key)] = (amount, r)
            for acct, bal in model.items():
                self.assertEqual(s.peek(f"acct:{acct}")["balance"], bal, f"case {case}")

    def test_P4_key_scoped_per_account(self):
        s = make_store({"A1": 0, "A2": 0}, {"A1": ["alice"], "A2": ["alice"]})
        credit(s, 5, key="same", acct="A1")
        credit(s, 5, key="same", acct="A2")
        self.assertEqual((s.peek("acct:A1")["balance"], s.peek("acct:A2")["balance"]), (5, 5))

    def test_P4_key_scoped_per_caller(self):
        s = make_store({"A1": 0}, {"A1": ["alice", "bob"]})
        credit(s, 5, key="same", caller="alice")
        r = credit(s, 5, key="same", caller="bob")
        self.assertFalse(r.replayed)
        self.assertEqual(s.peek("acct:A1")["balance"], 10)

    def test_P5_key_reuse_with_different_amount_conflicts(self):
        s = make_store()
        credit(s, 10)
        with self.assertRaises(IdempotencyConflict):
            credit(s, 11)
        self.assertEqual(s.peek("acct:A1")["balance"], 110)


class TestValidation(unittest.TestCase):
    def test_P6_reject_non_positive_or_non_int_amounts(self):
        bad = [0, -1, -10**9, 1.5, 2.0, "5", None, True, False, b"1", MAX_AMOUNT + 1]
        for amount in bad:
            s = make_store()
            before = s.snapshot()
            with self.assertRaises(InvalidRequest, msg=repr(amount)):
                credit(s, amount)
            self.assertEqual(s.snapshot(), before)

    def test_P6_random_non_positive_never_writes(self):
        rng = random.Random(7)
        s = make_store()
        before = s.snapshot()
        for _ in range(CASES):
            with self.assertRaises(InvalidRequest):
                credit(s, -rng.randint(0, 10**12), key=f"k{rng.random()}")
        self.assertEqual(s.snapshot(), before)

    def test_F1_empty_and_oversized_and_control_char_ids(self):
        for kw in ({"acct": ""}, {"key": ""}, {"caller": ""}, {"acct": "A" * 129},
                   {"key": "k" * 129}, {"caller": "a\nb"}, {"key": "k\x00"},
                   {"acct": None}, {"key": 5}, {"caller": None}):
            s = make_store()
            before = s.snapshot()
            with self.assertRaises(InvalidRequest, msg=str(kw)):
                credit(s, **kw)
            self.assertEqual(s.snapshot(), before)

    def test_F2_max_amount_accepted_and_balance_limit_enforced(self):
        s = make_store({"A1": 0})
        self.assertEqual(credit(s, MAX_AMOUNT).balance_after, MAX_AMOUNT)
        s = make_store({"A1": MAX_BALANCE - 5})
        with self.assertRaises(BalanceLimitExceeded):
            credit(s, 6)
        self.assertEqual(s.peek("acct:A1")["balance"], MAX_BALANCE - 5)
        self.assertEqual(credit(s, 6 - 1, key="fits").balance_after, MAX_BALANCE)

    def test_F3_limit_rejection_does_not_burn_the_key(self):
        s = make_store({"A1": MAX_BALANCE})
        with self.assertRaises(BalanceLimitExceeded):
            credit(s, 1)
        self.assertIsNone(s.peek('idem|["A1", "alice", "k1"]'))


class TestAuthorization(unittest.TestCase):
    def test_P7_unauthorized_rejected_no_write(self):
        s = make_store({"A1": 100}, {"A1": ["alice"]})
        before = s.snapshot()
        with self.assertRaises(AccessDenied):
            credit(s, 10, caller="mallory")
        self.assertEqual(s.snapshot(), before)

    def test_P7_unknown_account_indistinguishable_from_denied(self):
        s = make_store()
        with self.assertRaises(AccessDenied) as a:
            credit(s, 10, acct="NOPE")
        with self.assertRaises(AccessDenied) as b:
            credit(s, 10, caller="mallory")
        self.assertEqual((a.exception.code, str(a.exception)), (b.exception.code, str(b.exception)))

    def test_P8_no_balance_in_errors_or_logs(self):
        s = make_store({"A1": 987654321}, {"A1": ["alice"]})
        with self.assertLogs("credits", level="DEBUG") as logs:
            for kw in ({"caller": "mallory"}, {"amount": -1}, {"acct": "NOPE"}):
                with self.assertRaises(CreditError) as e:
                    credit(s, **kw)
                self.assertNotIn("987654321", str(e.exception))
            credit(s, 3, key="ok")
            credit(s, 3, key="ok")
        text = "\n".join(logs.output)
        self.assertNotIn("987654321", text)
        self.assertNotIn("987654324", text)

    def test_P9_denied_caller_cannot_replay_other_callers_key(self):
        s = make_store({"A1": 0}, {"A1": ["alice"]})
        credit(s, 10, key="secret")
        with self.assertRaises(AccessDenied):
            credit(s, 10, key="secret", caller="mallory")

    def test_P9_access_revoked_blocks_replay(self):
        s = make_store({"A1": 0}, {"A1": ["alice"]})
        credit(s, 10, key="k")
        s.seed("acl:A1", [])
        with self.assertRaises(AccessDenied):
            credit(s, 10, key="k")

    def test_P10_other_account_untouched(self):
        s = make_store({"A1": 1, "A2": 2}, {"A1": ["alice"], "A2": ["bob"]})
        for caller in ("alice", "bob", "mallory"):
            for acct in ("A1", "A2"):
                try:
                    credit(s, 5, key=f"{caller}{acct}", acct=acct, caller=caller)
                except AccessDenied:
                    pass
        self.assertEqual((s.peek("acct:A1")["balance"], s.peek("acct:A2")["balance"]), (6, 7))

    def test_F4_acl_present_but_account_record_missing(self):
        s = make_store()
        s.seed("acl:GHOST", ["alice"])
        with self.assertRaises(AccountNotFound):
            credit(s, 1, acct="GHOST")


class TestConcurrency(unittest.TestCase):
    def test_P11_threads_same_key_apply_once(self):
        for _ in range(50):
            s = make_store({"A1": 0})
            results, errors = [], []
            barrier = threading.Barrier(8)

            def work():
                barrier.wait()
                try:
                    results.append(credit(s, 10, config=cfg(max_attempts=50)))
                except CreditError as e:
                    errors.append(e)

            ts = [threading.Thread(target=work) for _ in range(8)]
            [t.start() for t in ts]
            [t.join() for t in ts]
            self.assertEqual(errors, [])
            self.assertEqual(s.peek("acct:A1")["balance"], 10)
            self.assertEqual(len(set(results)), 1)
            self.assertEqual(sum(1 for r in results if not r.replayed), 1)

    def test_P12_threads_distinct_keys_sum_preserved(self):
        s = make_store({"A1": 0})
        n = 16
        barrier = threading.Barrier(n)

        def work(i):
            barrier.wait()
            credit(s, i + 1, key=f"k{i}", config=cfg(max_attempts=200))

        ts = [threading.Thread(target=work, args=(i,)) for i in range(n)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(s.peek("acct:A1")["balance"], sum(range(1, n + 1)))

    def test_P11_deterministic_interleaving_competitor_commits_first(self):
        """Worker B commits the same key between worker A's read and A's commit."""
        inner = make_store({"A1": 0})
        outcome = {}
        fs = FaultyStore(inner, before_commit=lambda: outcome.setdefault("b", credit(inner, 10)))
        a = credit(fs, 10)
        self.assertEqual(inner.peek("acct:A1")["balance"], 10)
        self.assertFalse(outcome["b"].replayed)
        self.assertTrue(a.replayed)
        self.assertEqual(a.balance_after, outcome["b"].balance_after)


class TestFailureModes(unittest.TestCase):
    def test_P13_crash_after_commit_retry_returns_original(self):
        inner = make_store({"A1": 0})
        fs = FaultyStore(inner, fail_after=1)
        r = credit(fs, 10)  # first attempt commits then raises; internal retry replays
        self.assertTrue(r.replayed)
        self.assertEqual(inner.peek("acct:A1")["balance"], 10)

    def test_P13_caller_retry_after_unavailable_is_safe(self):
        inner = make_store({"A1": 0})
        fs = FaultyStore(inner, fail_after=100)
        with self.assertRaises(StorageUnavailable):
            credit(fs, 10, config=cfg(max_attempts=3))
        self.assertEqual(inner.peek("acct:A1")["balance"], 10)
        again = credit(inner, 10)
        self.assertTrue(again.replayed)
        self.assertEqual(inner.peek("acct:A1")["balance"], 10)

    def test_F5_storage_down_bounded_retries_no_write(self):
        inner = make_store()
        before = inner.snapshot()
        fs = FaultyStore(inner, fail_before=[StorageError("down")] * 100)
        with self.assertRaises(StorageUnavailable) as e:
            credit(fs, 10, config=cfg(max_attempts=4))
        self.assertEqual(fs.calls, 4)
        self.assertTrue(e.exception.retryable)
        self.assertEqual(inner.snapshot(), before)

    def test_F6_conflict_storm_exhausts_budget(self):
        fs = FaultyStore(make_store(), fail_before=[TransactionConflict("x")] * 100)
        with self.assertRaises(StorageUnavailable):
            credit(fs, 10, config=cfg(max_attempts=3))
        self.assertEqual(fs.calls, 3)

    def test_F7_transient_then_success(self):
        inner = make_store()
        fs = FaultyStore(inner, fail_before=[StorageError("blip"), TransactionConflict("c")])
        self.assertEqual(credit(fs, 10, config=cfg(max_attempts=5)).balance_after, 110)

    def test_F8_backoff_is_jittered_bounded_and_uses_sleep_hook(self):
        sleeps = []
        fs = FaultyStore(make_store(), fail_before=[StorageError("x")] * 100)
        c = cfg(max_attempts=6, base_delay=0.01, max_delay=0.05, sleep=sleeps.append,
                rng=random.Random(1))
        with self.assertRaises(StorageUnavailable):
            credit(fs, 10, config=c)
        self.assertEqual(len(sleeps), 5)
        self.assertTrue(all(0 <= d <= 0.05 for d in sleeps))
        self.assertGreater(len(set(sleeps)), 1)

    def test_F9_kill_switch_touches_nothing(self):
        fs = FaultyStore(make_store())
        with self.assertRaises(CreditsDisabled):
            credit(fs, 10, config=cfg(enabled=False))
        self.assertEqual(fs.calls, 0)

    def test_F10_deterministic_simulation_random_faults(self):
        """Clients retry the same key through random faults and lost responses."""
        for seed in range(200):
            rng = random.Random(seed)
            inner = make_store({"A1": 0})
            expected, results = 0, {}
            for i in range(rng.randint(1, 8)):
                amount, key = rng.randint(1, 500), f"k{i}"
                expected += amount
                faults = [rng.choice([StorageError("e"), TransactionConflict("c")])
                          for _ in range(rng.randint(0, 3))]
                fs = FaultyStore(inner, fail_before=faults, fail_after=rng.randint(0, 2))
                for _ in range(20):
                    try:
                        results[key] = credit(fs, amount, key=key, config=cfg(max_attempts=2))
                        break
                    except StorageUnavailable:
                        continue
                else:
                    self.fail("never succeeded")
                dup = credit(inner, amount, key=key)
                self.assertEqual(dup.balance_after, results[key].balance_after, seed)
            self.assertEqual(inner.peek("acct:A1")["balance"], expected, f"seed {seed}")


class TestErrorSet(unittest.TestCase):
    def test_P14_only_documented_errors_escape(self):
        rng = random.Random(99)
        pool = [None, "", "A1", "NOPE", "alice", "mallory", 0, -5, 3, 10**13, 1.5, True, "x" * 200, "k"]
        s = make_store()
        for _ in range(CASES):
            args = [rng.choice(pool) for _ in range(4)]
            try:
                apply_credit(s, args[0], args[1], args[2], args[3], cfg())
            except DOCUMENTED:
                pass
        self.assertGreaterEqual(s.peek("acct:A1")["balance"], 100)

    def test_P14_unexpected_store_exception_is_wrapped(self):
        class Boom:
            def transaction(self, fn):
                raise RuntimeError("secret internals 12345")
        with self.assertRaises(StorageUnavailable) as e:
            credit(Boom(), 5, config=cfg(max_attempts=2))
        self.assertNotIn("12345", str(e.exception))


if __name__ == "__main__":
    unittest.main()
