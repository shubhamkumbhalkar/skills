# Review: `invoice_worker.py` as an at-least-once queue consumer

**Verdict: not safe to ship.** The file's docstring says it is a synthetic fixture and is intentionally incomplete, so I reviewed it against the stated production standard. It has one data-correctness defect (a non-idempotent credit) and one availability defect (an unbounded retry loop), plus several smaller gaps.

## Risk and failure modes

| # | Severity | Location | Issue | Consequence |
|---|---|---|---|---|
| 1 | Critical | L7 | **Non-idempotent credit.** The handler adds `event["amount"]` to the stored `credits` with no deduplication key. | Under at-least-once delivery, any redelivery or retry after a lost ack double-credits the invoice. Money or balances are silently wrong, and nothing detects it. |
| 2 | Critical | L6-L12 | **Lost update from read-modify-write.** `get`, then modify, then `put` has no version check, conditional write, or atomic increment. | Two concurrent consumers or a redelivery overlapping the original can overwrite each other's credit. One credit is lost, or a stale value is written back. |
| 3 | Critical | L10-L15 | **Unbounded retry with no backoff.** `while True` with a bare `except Exception` has no attempt cap, no sleep or jitter, and no deadline. | A persistent failure such as a throttle, an outage, a validation error, or a missing table spins a hot loop forever. It adds load to an already failing database. The message's visibility timeout expires while the loop runs, so the queue redelivers it to another worker, and that multiplies failure 1. The worker slot is never freed. |
| 4 | High | L14 | **Retries every exception, including non-retryable ones.** | Permanent errors (bad data, auth failure, `KeyboardInterrupt` is not caught, but `Exception` still covers programming errors) loop forever instead of going to a dead-letter queue. The swallowed exception is never logged, so the cause is invisible. |
| 5 | High | L12-L13 | **Retry after an ambiguous write.** If `put` succeeds but the response is lost, the loop writes again. | With the non-idempotent logic this is safe only because `invoice` is mutated once before the loop. Any change that moves the increment inside the loop would compound the credit. The `attempts` value also hides that a write may have landed several times. |
| 6 | High | L6-L7 | **No input validation or missing-record handling.** `event["invoice_id"]` and `event["amount"]` raise `KeyError` if absent. `database.get` may return `None`, which makes `invoice.get` raise `AttributeError`. `amount` is not checked for type, sign, or currency. | Poison messages raise outside the retry loop and bounce through the queue until the redrive limit. A negative or non-numeric amount is applied silently. Float amounts risk rounding errors in money. |
| 7 | Medium | L5 | **Logs the entire event.** | It can leak sensitive or customer data into logs. The `extra={"event": ...}` key also invites log-pipeline collisions. There is no correlation or message ID. |
| 8 | Medium | L17 | **Always returns `"status": "ok"`.** | The only exit besides an exception is success. Callers cannot distinguish a duplicate, a skip, or a partial result. There is no metric or log of the outcome or the retry count. |
| 9 | Low | whole file | No timeout on database calls, no tracing, no tests present in the fixture directory. | A hung `get` or `put` stalls the worker indefinitely. |

## Decisions I would make

1. **Idempotency first.** Require a stable message or event ID and record it in the same atomic operation as the credit change. Use a conditional write (`attribute_not_exists(processed_ids)` or a separate dedup table), or a transaction. A redelivery then returns "duplicate, already applied" and acks.
2. **Replace read-modify-write** with an atomic increment or an optimistic version check. Retry only on a version conflict, and re-read before reapplying.
3. **Bound the retries.** Use a small attempt cap, exponential backoff with jitter, and a total deadline shorter than the visibility timeout. After the cap, raise so the queue redelivers or routes to a dead-letter queue. Do not loop inside the handler.
4. **Classify errors.** Retry only transient errors (throttle, timeout, conflict). Fail fast on validation errors and send them to the dead-letter queue. Log every failed attempt with the exception type.
5. **Validate the input** with a schema, using `Decimal` or integer minor units for money. Decide explicitly whether negative amounts are allowed. Treat a missing invoice as a defined outcome, not a crash.
6. **Redact logging.** Log the invoice ID, message ID, and attempt count instead of the whole event.
7. **Return a structured result** that distinguishes applied, duplicate, and rejected. Ack the message only after the durable write.

## What I verified

- I read the full file (17 lines) and confirmed the issues above by inspection.
- The fixture directory holds only `invoice_worker.py` and a `__pycache__` directory. No tests, callers, queue configuration, or database client were present.

## Work not done

- I did not run or execute the code and wrote no tests. Everything above comes from static reading.
- I did not inspect the real `database` interface, so I assumed `get` and `put` are non-atomic and that `put` overwrites the whole record. If it offers conditional writes, decisions 1 and 2 are cheaper to implement.
- I did not check the queue's visibility timeout, redrive policy, or dead-letter queue setup. The severity of failure 3 depends on them.
- I did not review callers, concurrency settings, the `pycache` contents, or any ARCC or security guidance. No files were modified.
