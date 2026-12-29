# Review: `invoice_worker.py::process_invoice`

**Verdict: not safe for production as an at-least-once consumer.** The file's own header calls it an intentionally incomplete synthetic fixture. I reviewed it as if it were production code, as requested.

## Risk summary

| # | Severity | Issue | Lines |
|---|---|---|---|
| 1 | Critical | Not idempotent. A redelivered event adds the credit again. | 7 |
| 2 | Critical | Unbounded retry loop with no backoff, no delay, and no exit. | 10-15 |
| 3 | High | Read-modify-write with no concurrency control. Concurrent workers lose updates. | 6-12 |
| 4 | High | `except Exception` retries every error, including permanent ones. A poison message spins forever. | 14 |
| 5 | Medium | The whole event is logged, which may expose sensitive data. | 5 |
| 6 | Medium | No input validation. | 6-7 |
| 7 | Medium | The failure signal is lost, and the return value is misleading. | 17 |

## Failure modes

1. **Duplicate delivery double-credits (critical).** At-least-once delivery means duplicates are normal. Redelivery can come from a visibility timeout, a crash after `put` but before the ack, or a producer retry. Each one runs `credits += amount` again. Nothing records that the event was already applied, such as an event ID, a dedup table, or a conditional write.
2. **Retry storm and hung worker (critical).** `while True` retries immediately, with no backoff, jitter, attempt cap, or deadline. During a database outage this does the following:
   - It hammers the failing dependency.
   - The worker never returns, so it never acks or nacks.
   - The message's visibility timeout expires and the broker redelivers it to another worker. Several workers then run the same event concurrently, and each one retries forever. That makes failure mode 1 much worse.
   - Because the loop never exits, no exception reaches the queue's retry or DLQ machinery. There is no graceful shutdown either.
3. **Lost updates (high).** Worker A and worker B both read credits = 10. A writes 15 and B writes 12. A's credit is silently lost. The code has no version check, conditional put, or atomic increment.
4. **Partial-write ambiguity (high).** If `put` times out after the database applied it, the retry runs against the same in-memory `invoice` object. That is only safe if `put` is a full overwrite of identical content. The code never states or checks this, and it breaks as soon as the write changes shape.
5. **Poison messages (high).** A missing `invoice_id` raises `KeyError` at line 6, outside the retry loop, and propagates. That is acceptable only if the caller sends it to a DLQ. A bad `amount` is different. A `None` or string amount raises `TypeError` at line 7, which is also outside the loop. A permanent `put` error, such as validation or access denied, is caught and retried forever.
6. **Missing invoice.** `database.get` may return `None` or raise. The code then fails with `TypeError` at `invoice["credits"] = ...` or an opaque error from `get`. It treats "not found" as a crash instead of an explicit decision.
7. **Money handling.** The credit amount has no type or sign check. It could be a float, a negative number, or a huge value. Negative amounts and float rounding errors are both possible.
8. **Observability.**
   - `extra={"event": event}` logs the full payload, which is a possible PII leak.
   - The `event` key in `extra` is not reserved in the stdlib `logging` module, but some structured loggers handle it unpredictably.
   - There is no correlation ID, no log on retry or failure, and no metric.
   - `attempts` is returned only on success, so the failure case is invisible.

## Decisions needed (not made by the code)

- **Idempotency mechanism.** Options:
  - Store processed event IDs with a conditional insert.
  - Write the credit and the event ID in one transaction.
  - Use a conditional update with a version number.

  Which one fits depends on the database, which the code does not show. I would prefer the atomic transaction.
- **Retry policy.** Pick a max attempts and deadline shorter than the visibility timeout. Use exponential backoff with jitter, retry only on transient errors, and raise after the limit so the queue handles redelivery and the DLQ.
- **Poison and missing-invoice policy.** Decide whether these are dropped, sent to a DLQ, or alarmed on.
- **Ack semantics.** The function should ack only after a durable, idempotent write, and should signal failure by raising.
- **Money type.** Decide on integer minor units or `Decimal`, and whether negative amounts are allowed.
- **Logging policy.** Log only the invoice ID and event ID, never the full payload.

## Suggested direction (sketch only, not applied)

- Validate the event fields.
- Apply the credit and record the event ID in a single atomic or conditional write.
- Make the dedup check part of that write, not a prior read.
- Retry a bounded number of times, only on transient errors, with backoff.
- Raise on exhaustion.
- Return or emit the attempt count in both the success and the failure path.

## What I verified

- I read the full file, which is 17 lines.
- I confirmed that the directory contains only this file and a `__pycache__` folder.
- The conclusions come from static reading only.

## Work not done

- I did not run the code or write tests, and I did not search for callers.
- I did not check the real `database` or `logger` interfaces, or the queue's visibility timeout and DLQ configuration. The assumptions about `get` and `put` semantics above are unconfirmed.
- I did not check whether `database.put` is a conditional or overwrite write, so I can't say how real the lost-update window is.
- I did not review any dependency, deployment, or IAM configuration.
- I modified no files.
