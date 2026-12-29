# Review: `invoice_worker.py`

**Verdict: not safe for production as an at-least-once consumer.** The file calls itself an "intentionally incomplete" synthetic fixture. I reviewed it as if it were real code, as you asked.

## Risk

| # | Severity | Finding | Lines |
|---|---|---|---|
| 1 | Critical | **Not idempotent.** Each delivery runs `credits += amount`. A redelivery, visibility-timeout expiry, or consumer crash after `put` but before ack applies the credit again. At-least-once delivery guarantees duplicates, so credits will be over-granted. | 7 |
| 2 | Critical | **Unbounded retry loop with no backoff.** `while True` with a bare `except Exception` retries forever. A persistent failure (throttling, permissions, a validation error, a poison message) causes a hot spin. The spin burns CPU and hammers the database. It never returns, so the message is never acked or sent to a DLQ, and the worker slot is held indefinitely. | 10-15 |
| 3 | High | **Lost update (read-modify-write race).** `get`, then mutate, then `put` is unconditional. Two concurrent workers on the same invoice read the same base value, and the last writer silently discards the other's credit. There is no version check, conditional write, or atomic increment. | 6-12 |
| 4 | High | **Retry after an ambiguous failure can double-apply.** `put` may succeed server-side yet raise (timeout, connection reset). The `invoice` object is already mutated in memory, so the retry rewrites the same value. That is harmless only by accident, and the same ambiguity combined with finding 3 can overwrite concurrent writers. | 12-15 |
| 5 | Medium | **All exceptions are swallowed and none are logged.** `except Exception` hides programming errors such as `TypeError` and `KeyError` alongside transient ones. Nothing is logged or counted, so an outage looks like a hang. | 14-15 |
| 6 | Medium | **Missing input and record validation.** `event["invoice_id"]` and `event["amount"]` raise `KeyError` on a malformed message, and that happens outside the retry loop. `amount` is not checked for type, sign, or magnitude. A string, a float, `None`, or a negative number would be applied or would crash. `database.get` may return `None` for a missing invoice, which causes an `AttributeError` or `TypeError`. | 6-7 |
| 7 | Medium | **Sensitive data in logs.** The whole `event` is logged at info level. Invoice payloads may contain customer or financial data, and logging them is a data-handling and log-injection risk. | 5 |
| 8 | Low | **Misleading return value.** It always returns `"ok"`, and `attempts` counts failures, not attempts. | 17 |
| 9 | Low | **Floating-point money risk.** If `amount` is a float, credits accumulate rounding error. Use integer minor units or `Decimal`. | 7 |

## Failure modes

- **Duplicate delivery:** credits are double-applied (finding 1).
- **Crash after `put`, before ack:** the message is redelivered and the credit is applied again.
- **Concurrent consumers on one invoice:** a credit is lost (finding 3), or a duplicate is applied.
- **Database outage or throttling:** an infinite, un-backed-off retry loop. The worker hangs, the message's visibility timeout expires, and a second consumer starts the same work. This amplifies duplicates and load on a database that is already struggling.
- **Poison message** (a permanent error, such as a deleted invoice or bad schema): it either crashes with an uncaught exception (no DLQ routing logic is visible) or loops forever.
- **Redelivery loop:** an uncaught exception means no ack, so the queue redelivers until `maxReceiveCount`. Nothing here separates transient from permanent failures.
- **Observability gap:** no metrics, no error logs, and no correlation ID. A stuck worker is hard to detect.

## Decisions to make (not made here)

1. **Idempotency mechanism.** Options:
   - A conditional write keyed on an event or message ID, such as a processed-events table or a set of applied IDs on the invoice record.
   - An atomic increment combined with a dedupe-key conditional write in one transaction.

   I recommend a single transactional conditional write. It fixes findings 1, 3, and 4 together.
2. **Retry policy.** Use a bounded number of attempts with exponential backoff and jitter, for transient errors only. Let the queue's redelivery and DLQ handle the rest. Do not retry inside the handler indefinitely.
3. **Error taxonomy.** Decide which errors are retryable (throttling, timeouts) and which are poison (validation, missing invoice). Poison messages go to the DLQ and raise alarms.
4. **Money representation.** Choose integer minor units or `Decimal`.
5. **Log policy.** Log identifiers only (`invoice_id`, message ID), not the payload.
6. **Ack semantics.** Define when the message is acked. It should be only after the durable, idempotent write succeeds.

## What I verified

- I read the full file, 17 lines, with line numbers. The findings above come from static reading only.
- The directory contains only `invoice_worker.py` and a `__pycache__` folder. I found no tests, callers, or database or queue adapter to confirm behavior against.

## Work not done

- I did not run or test the code, and I did not execute any of the failure scenarios.
- I did not look at the real `database` interface. Its consistency model, conditional-write support, and exception types are unknown. So the retry classification and the fix options are untested assumptions.
- I did not check the queue configuration (visibility timeout, `maxReceiveCount`, DLQ, FIFO versus standard) or the caller's ack and exception handling.
- I did not inspect `__pycache__`, the git history, or other fixtures.
- I did not run a security or governance lookup (for example ARCC), so the logging and data-handling points rest on general judgment.
- I changed no files and proposed no patch.
