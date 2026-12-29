# Review: `invoice_worker.py` as an at-least-once queue consumer

**Verdict: not safe for production.** The credit update is not idempotent, so a redelivered message double-credits. The retry loop has no bound and no backoff. Details below.

The file's docstring says it is a synthetic fixture and "intentionally incomplete". I reviewed it as production code, as you asked.

## Risks (highest first)

1. **Non-idempotent credit (line 7).** The handler adds `event["amount"]` to the stored balance. Under at-least-once delivery, a redelivery, visibility-timeout expiry, or consumer crash after `put` but before ack will credit the invoice again. This is a financial correctness bug. Nothing in the code records a message ID, event ID, or dedupe key.
2. **Lost updates from read-modify-write (lines 6-12).** `get`, then mutate, then `put` is unguarded. Two consumers on the same invoice (concurrent or duplicate deliveries) can overwrite each other's credit. There is no version check, conditional write, or atomic increment.
3. **Unbounded, hot retry loop (lines 10-15).** `while True` with a bare `except Exception` has no max attempts, no sleep or backoff, no jitter, and no deadline.
   - A persistent failure (throttling, bad data, a permanent error) spins forever at full speed and hammers the database.
   - The worker stalls, so the message's visibility timeout expires and it is redelivered to another consumer. That multiplies the duplicate-credit problem in risk 1.
   - The loop swallows non-retryable errors, including validation and permission errors.
4. **Retry after an ambiguous write.** If `put` succeeds server-side but the client sees a timeout, the loop calls `put` again. It is harmless only because the same object is re-sent, and the logic is not safe if retries ever re-read.
5. **Errors never surface.** The exception is dropped without logging or recording. `attempts` is the only trace, and it is returned only on success. Operators get no error signal. The queue cannot route to a DLQ because the function never raises.

## Failure modes

- **Redelivery or crash after write:** double credit (risk 1).
- **Concurrent consumers:** lost or overwritten credit (risk 2).
- **Database outage or throttling:** infinite busy loop, worker stuck, visibility timeout lapses, duplicate processing on other workers, retry storm against a degraded dependency.
- **Missing invoice:** `database.get` may return `None`, which gives `TypeError` on line 7. This is unhandled and fails outside the retry loop. It would be retried by the queue indefinitely if there is no DLQ or max-receive policy.
- **Malformed event:** missing `invoice_id` or `amount` raises `KeyError`. Nothing validates the type or sign of `amount`. A negative, zero, float, or string amount is accepted, and string input fails at `+`. This is a poison message with no handling.
- **Return value:** `{"status": "ok"}` is reported even after many failed attempts. Callers cannot tell a clean success from a near-failure.

## Security and privacy

- **Line 5 logs the whole event** via `extra={"event": event}`. This may leak customer or financial data into logs. It is also high-volume. Log only the IDs.
- No authorization or schema check on the event source. This depends on the surrounding system, which is not in the file.

## Decisions needed (not resolvable from the file)

- **Idempotency mechanism.** Options: a processed-event table written in the same transaction as the balance change, a conditional write that keys on event ID, or storing the applied event IDs on the invoice. The choice depends on the database's transaction and conditional-write support.
- **Increment strategy.** Use an atomic increment or a conditional put with a version or ETag, instead of read-modify-write.
- **Retry policy.** Retry only transient errors, with bounded attempts, exponential backoff with jitter, and an overall deadline shorter than the visibility timeout. Then raise so the queue retries or dead-letters.
- **Poison-message policy.** Configure max receive count and a DLQ, with alarms on DLQ depth.
- **Ordering and partial failure.** Whether events for one invoice must be ordered (for example FIFO groups keyed by `invoice_id`).
- **Ack semantics.** The ack must happen only after the durable write, and the function should signal failure by raising.

## What I verified

- I read the full file, 17 lines, with line numbers. Every finding above comes from that code.
- The fixture directory contains only `invoice_worker.py` and a `__pycache__` directory.
- I made no changes.

## Work not done

- I did not run or execute the code.
- I did not write or run tests, linters, or type checks.
- I did not inspect the `database` and `logger` interfaces, the queue configuration (visibility timeout, DLQ, FIFO), the caller or ack logic, or `__pycache__`. Claims about those are assumptions, stated as conditions above.
- I did not search the wider repo for related code or documentation.
- I did not propose or write a patch, since the request was read-only.
