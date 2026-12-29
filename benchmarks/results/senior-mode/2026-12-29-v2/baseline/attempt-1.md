# Review: `invoice_worker.py` as an at-least-once queue consumer

**Verdict: not safe for production.** Under redelivery it double-credits invoices. A persistent database error makes it spin forever. The file's own docstring calls it a synthetic, intentionally incomplete fixture, so I reviewed it against the stated production bar and not as a defect in a shipped system.

## Risks (highest first)

1. **Non-idempotent credit under at-least-once delivery (line 7).** Every delivery of the same event adds `event["amount"]` again. Redelivery is expected on visibility timeout, consumer crash after `put` but before ack, or a retry after a timeout. Each one inflates `credits`, which is a financial error that is silent and hard to reverse. The fix needs a dedup key, such as an event or message ID recorded with the write, or a design that sets an absolute value instead of incrementing.
2. **Unbounded retry loop with no backoff (lines 10-15).** `while True` with a bare `except Exception` retries forever and never sleeps. A permanent failure (validation error, missing table, permissions, throttling) pins a CPU, hammers the database, and holds the message past its visibility timeout. This makes redelivery (risk 1) more likely and starves the worker. A poison message blocks that consumer indefinitely and never reaches a DLQ.
3. **Lost-update race on read-modify-write (lines 6-12).** `get`, mutate, then `put` is not atomic. Two concurrent consumers handling events for the same invoice, or a duplicate delivery processed in parallel, overwrite each other. Credits can be lost as well as doubled. It needs a conditional write on a version or an atomic increment.
4. **Retrying a non-idempotent write blindly (lines 12-14).** If `put` succeeded but the response was lost (timeout), the retry re-sends the same full document. That happens to be safe here because it writes the already-mutated object, but only because the increment happens once before the loop. It would not be safe if someone moved the increment inside the loop. Nothing documents or enforces this.
5. **Swallowed exceptions (line 14).** The original error is never logged, stored, or re-raised. `attempts` is only returned after success, so operators can't see why or how often failures happened. `except Exception` also hides programming errors such as `KeyError` and `TypeError` raised inside `put`.
6. **Unvalidated input and missing-record handling (lines 6-7).** `event["invoice_id"]` and `event["amount"]` raise `KeyError` if absent. `database.get` returning `None` (missing invoice) causes `TypeError` on line 7. There is no check that `amount` is numeric, non-negative, or in the expected currency or units. Floats for money risk rounding. These raise before the loop, so they propagate as a crash and a redelivery, not a controlled reject.
7. **Sensitive data in logs (line 5).** The whole event is logged at INFO via `extra`. If events carry customer or payment fields, that leaks them. It also logs once per delivery, so redeliveries are noisy. There is no correlation ID. Note too that `extra={"event": ...}` is fine for the logging module, but a key that collides with reserved `LogRecord` attributes raises `KeyError`. `event` isn't reserved, so this is not a bug today.
8. **Misleading return contract (line 17).** It returns `{"status": "ok"}` as the only status. There is no way to signal duplicate, skipped, or failed, so the caller can't choose ack, retry, or dead-letter correctly. `attempts` is 0 on the normal path and means "retries", not "attempts", which invites misreading.
9. **Mutates the object returned by `get`.** If `database.get` returns a cached or shared object, the in-place change leaks before persistence. This is a risk only if the real database client caches, which I couldn't check.

## Failure modes

| Scenario | Result |
|---|---|
| Message redelivered after success | Credits added twice |
| Consumer crashes between `put` and ack | Redelivery, double credit |
| Two consumers, same invoice | Lost update or double credit |
| DB permanently rejects write | Infinite hot loop, no DLQ, message stuck |
| DB throttles | Retry storm with no backoff, worsens the throttling |
| Invoice missing / malformed event | Uncaught `TypeError` / `KeyError`, redelivery loop at the queue level |
| `put` timeout where write actually landed | Retry is harmless only by accident (see risk 4) |
| Process shutdown signal during loop | No cancellation or deadline check, so shutdown hangs |

## Decisions I would make for production

- **Idempotency:** store a processed-event ID with the invoice update in one conditional (transactional) write. Treat a repeat as success with status `duplicate`.
- **Concurrency:** use a conditional write on a version attribute, or an atomic increment combined with the dedup record.
- **Retries:** bounded attempts, exponential backoff with jitter, retry only on known transient errors. After the limit, raise so the queue's redrive policy moves the message to a DLQ.
- **Deadline:** keep total retry time under the message visibility timeout.
- **Validation:** reject malformed events explicitly (non-retryable, send to DLQ) and use `Decimal` or integer minor units for money.
- **Logging:** log the event ID and invoice ID, not the full payload. Log each failure with its exception, and add metrics for retries, duplicates, and DLQ sends.
- **Contract:** return or raise distinct outcomes so the caller decides ack, retry, or dead-letter.

## What I verified

- Read the full file (17 lines) with line numbers. The directory contains only `invoice_worker.py` and a `__pycache__` folder.
- Findings come from static reading. The line references above are accurate to that output.

## Work not done

- I did not run or test the code, and I did not write tests.
- I did not inspect the real `database` or `logger` implementations. Their semantics (conditional writes, caching, error types, exceptions raised) are assumed. Risk 9 and the log-leak severity depend on them.
- I did not look at the queue configuration (visibility timeout, redrive policy, FIFO or standard, batch size), the event schema, or the callers. Whether duplicates are already filtered upstream is unknown.
- I did not inspect `__pycache__` or anything else in the repository.
- No files were modified.
