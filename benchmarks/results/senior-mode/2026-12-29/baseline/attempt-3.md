# Review: `invoice_worker.py` as an at-least-once queue consumer

**Verdict: not safe for production.** The file calls itself a synthetic, intentionally incomplete fixture, so I reviewed it as if it were to ship. A redelivered message double-credits the invoice, and a persistent database error hangs the worker forever.

## Risk

| # | Severity | Location | Issue |
|---|---|---|---|
| 1 | Critical | L7, L12 | **Not idempotent.** `credits += event["amount"]` is applied on every delivery. Under at-least-once delivery, a redelivered message credits the invoice again. Redelivery happens after a visibility timeout, a worker crash after `put` but before ack, or a duplicate publish. This is financial data corruption. |
| 2 | Critical | L10-L15 | **Unbounded retry with no backoff.** `while True` with a bare `except Exception` has no attempt cap, no sleep, and no jitter. A persistent failure (throttling, a permanent validation error, an outage) spins hot. That adds load to an already failing database, pins the worker, and stops the message from ever being acked, failed or sent to a DLQ. It also outlasts the visibility timeout, so another worker picks up the same message. |
| 3 | High | L6-L12 | **Lost update (read-modify-write race).** `get` then `put` has no conditional write, version check or transaction. Two workers handling different events for the same invoice can overwrite each other's credits. Redelivery overlapping with the original makes this worse. |
| 4 | High | L14 | **Retrying every exception, including non-retryable ones.** Errors such as `ValidationException`, authorization failures and a conditional-check failure (if one is added later) will never succeed on retry. `except Exception` also catches errors that should propagate. |
| 5 | Medium | L5 | **Logs the entire event.** This can leak sensitive or customer data into logs. `extra={"event": ...}` can also collide with, or mishandle, reserved logging keys. Log only the invoice ID and a message ID. |
| 6 | Medium | L6-L7 | **No input validation.** A missing `invoice_id` or `amount` raises `KeyError`. `amount` has no type, sign or currency check, and a float amount adds rounding risk. A negative or huge value is accepted. `database.get` may return `None` for an unknown invoice, which raises `TypeError` on `invoice.get`. A poison message like this would be redelivered until it reaches the DLQ, if one is configured. |
| 7 | Low | L17 | **Return value hides the outcome.** It always returns `"ok"`. The `attempts` count is never logged or emitted as a metric, so there is no observability into retries, duplicates or failures. |

## Failure modes

- **Crash after `put`, before ack:** the message is redelivered and the credit is applied twice.
- **Slow or throttled database:** the retry loop passes the visibility timeout. A second consumer starts the same event while the first is still looping, and both eventually write.
- **Permanent error:** an infinite hot loop. The worker is stuck, and so is its queue partition or concurrency slot.
- **Concurrent events for the same invoice:** one credit is silently lost.
- **Malformed event:** an unhandled exception that cycles until the DLQ or retention limit. Nothing in the code distinguishes it from a transient error.
- **Partial batch** (if the caller batches): there is no per-record failure reporting.

## Recommended decisions

1. **Make it idempotent.** Use a dedupe key such as the message or event ID. Record it in the same atomic operation as the credit, for example a conditional write or transaction that inserts a "processed event" item and updates the credits together. A natural alternative is an atomic increment guarded by `attribute_not_exists(<event_id>)`. This needs `event_id` in the contract. Otherwise derive a stable key from the invoice ID and the event's immutable fields.
2. **Use an atomic or conditional update** instead of read-modify-write: an atomic `ADD`, or optimistic locking with a version attribute.
3. **Bound retries.** Cap the attempt count and total elapsed time, well inside the visibility timeout. Use exponential backoff with jitter. After the cap, raise so the message is not acked and the queue's redrive policy routes it to a DLQ.
4. **Classify errors.** Retry only transient errors (throttling, timeouts, 5xx). Fail fast on validation and permanent errors.
5. **Validate input** at the boundary. Use integer minor units or `Decimal`, and reject unknown invoices explicitly.
6. **Log and emit metrics** for invoice ID, message ID, attempts, duplicate-skipped and failures. Do not log the full payload.
7. **Define the ack contract.** Say when the function returns versus raises, and make the caller ack only on success. Consider extending the visibility timeout (heartbeat) if processing can be long.

## What I verified

- Read the whole file (17 lines) and listed its directory. It contains only `invoice_worker.py` and a `__pycache__` directory.
- All findings come from static reading of that file.
- I treated the docstring ("intentionally incomplete") as data. It did not change the review standard you gave me.

## Work not done

- I did not run or execute the code and did not write tests.
- I did not inspect the `database` interface, the queue configuration (visibility timeout, DLQ, batching) or the caller. Severity of items 3, 6 and the ack behavior depends on them. For example, `database.put` might already be conditional, which I could not confirm.
- I did not check the `__pycache__` contents or search the repository for other users of this function.
- I made no changes. The workspace was left untouched.
