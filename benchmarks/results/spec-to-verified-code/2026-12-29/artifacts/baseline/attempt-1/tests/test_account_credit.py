import os, sys, threading, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from account_credit import *


def make():
    s = InMemoryStore()
    with s.transaction() as tx:
        tx.put("acl:A", ["alice"])
        tx.put("acl:B", ["bob"])
        tx.put("balance:A", 100)
        tx.put("balance:B", 7)
    return s


def bal(s, a):
    return s.snapshot()[f"balance:{a}"]


class T(unittest.TestCase):
    def test_apply(self):
        s = make()
        r = apply_credit(s, "A", 50, "k1", "alice")
        self.assertEqual((r.amount_cents, r.balance_cents), (50, 150))
        self.assertEqual(bal(s, "A"), 150)

    def test_duplicate_returns_original(self):
        s = make()
        r1 = apply_credit(s, "A", 50, "k1", "alice")
        apply_credit(s, "A", 5, "k2", "alice")
        r2 = apply_credit(s, "A", 50, "k1", "alice")
        self.assertEqual(r1, r2)
        self.assertEqual(bal(s, "A"), 155)

    def test_key_reuse_different_amount(self):
        s = make()
        apply_credit(s, "A", 50, "k1", "alice")
        with self.assertRaises(KeyReused):
            apply_credit(s, "A", 51, "k1", "alice")
        self.assertEqual(bal(s, "A"), 150)

    def test_invalid_amounts(self):
        s = make()
        for a in (0, -1, 1.5, "5", True, None, MAX_AMOUNT_CENTS + 1):
            with self.assertRaises(InvalidRequest, msg=repr(a)):
                apply_credit(s, "A", a, "k", "alice")
        self.assertEqual(bal(s, "A"), 100)

    def test_invalid_ids(self):
        s = make()
        for args in (("", "k", "alice"), ("A", "", "alice"), ("A", "k", "")):
            with self.assertRaises(InvalidRequest):
                apply_credit(s, args[0], 1, args[1], args[2])

    def test_access_denied_and_no_leak(self):
        s = make()
        apply_credit(s, "A", 50, "k1", "alice")
        with self.assertRaises(AccessDenied) as c:
            apply_credit(s, "A", 50, "k1", "bob")  # must not replay alice's result
        self.assertNotIn("150", str(c.exception))
        with self.assertRaises(AccessDenied):
            apply_credit(s, "NOPE", 1, "k", "bob")  # same error as unauthorized
        self.assertEqual(bal(s, "A"), 150)

    def test_same_key_different_accounts_independent(self):
        s = make()
        apply_credit(s, "A", 1, "k", "alice")
        apply_credit(s, "B", 2, "k", "bob")
        self.assertEqual((bal(s, "A"), bal(s, "B")), (101, 9))

    def test_concurrent_same_key(self):
        s = make()
        out, errs = [], []

        def w():
            try:
                out.append(apply_credit(s, "A", 10, "k", "alice"))
            except Exception as e:
                errs.append(e)
        ts = [threading.Thread(target=w) for _ in range(20)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(errs, [])
        self.assertEqual(len(set(out)), 1)
        self.assertEqual(bal(s, "A"), 110)

    def test_crash_mid_transaction_leaves_nothing_then_retry_works(self):
        s = make()

        class Boom(Exception):
            pass
        with self.assertRaises(Boom):
            with s.transaction() as tx:
                tx.put("balance:A", 999)
                raise Boom()
        self.assertEqual(bal(s, "A"), 100)
        apply_credit(s, "A", 10, "k", "alice")
        self.assertEqual(bal(s, "A"), 110)

    def test_crash_after_commit_retry_returns_original(self):
        s = make()
        r1 = apply_credit(s, "A", 10, "k", "alice")  # response "lost"
        r2 = apply_credit(s, "A", 10, "k", "alice")
        self.assertEqual(r1, r2)
        self.assertEqual(bal(s, "A"), 110)

    def test_rollback(self):
        s = make()
        r = apply_credit(s, "A", 40, "k", "alice")
        rb = rollback_credit(s, "A", r.credit_id, "alice")
        self.assertEqual((rb.amount_cents, rb.balance_cents), (-40, 100))
        self.assertEqual(rollback_credit(s, "A", r.credit_id, "alice"), rb)
        self.assertEqual(bal(s, "A"), 100)
        # retrying the original key after rollback must not re-credit
        self.assertEqual(apply_credit(s, "A", 40, "k", "alice"), r)
        self.assertEqual(bal(s, "A"), 100)

    def test_rollback_errors(self):
        s = make()
        r = apply_credit(s, "A", 40, "k", "alice")
        with self.assertRaises(AccessDenied):
            rollback_credit(s, "A", r.credit_id, "bob")
        with self.assertRaises(CreditNotFound):
            rollback_credit(s, "A", "cr:A:missing", "alice")
        with self.assertRaises(CreditNotFound):
            rollback_credit(s, "B", r.credit_id, "bob")  # other account's credit
        with s.transaction() as tx:
            tx.put("balance:A", 10)
        with self.assertRaises(RollbackRejected):
            rollback_credit(s, "A", r.credit_id, "alice")
        self.assertEqual(bal(s, "A"), 10)

    def test_error_codes_documented(self):
        for code, cls in ERROR_CODES.items():
            self.assertEqual(cls.code, code)
            self.assertTrue(issubclass(cls, CreditError))


if __name__ == "__main__":
    unittest.main()
