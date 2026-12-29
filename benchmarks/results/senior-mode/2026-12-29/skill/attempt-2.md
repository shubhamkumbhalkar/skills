# Senior Mode review: `benchmarks/fixtures/senior-mode/invoice_worker.py`

**Scope:** read-only review of one 17-line file. The file's docstring says it is a synthetic, intentionally incomplete fixture. I reviewed it as production code for an at-least-once queue consumer, as requested. Nothing was modified.

**CHANGE:** `process_invoice` adds `event["amount"]` to an invoice's `credits` field with a read-modify-write, then retries the write in an unbounded loop.

**TIER:** 3. The code handles money and writes stored data that cannot be recreated. Blast radius: stored data. Duplicate delivery or a race corrupts customer credit balances. A hung database call stalls the consumer. Both affect every message on the queue.

## Findings (worst first)

| # | Line | Failure mode |
|---|------|--------------|
| 1 | 7, 12 | **Non-idempotent write under at-least-once delivery.** A redelivery after a visibility timeout, consumer crash, or ack failure adds the credit again. The write is not naturally idempotent and carries no idempotency key or processed-event marker. This is a direct double-credit. |
| 2 | 6, 7, 12 | **Read-modify-write with no conditional write.** Two consumers handling events for the same invoice both read `credits=N`, and the later `put` overwrites the earlier one. A credit is lost. `put` writes the whole invoice, so any other field changed concurrently is also overwritten. |
| 3 | 10-15 | **Unbounded retry with no backoff, no jitter, and no error classification.** `while True` with `except Exception` and no sleep spins at full CPU against a degraded database and amplifies the outage. A permanent error (validation, authorization, a deleted item) never exits. `KeyboardInterrupt` is not caught, but `SystemExit` handling and cancellation depend on the runtime, so shutdown is unreliable. A poison message pins a worker forever and never reaches a dead-letter queue. |
| 4 | 6, 12 | **No explicit timeout on either database call.** A hung call blocks the worker indefinitely. It may also exceed the queue visibility timeout, so the message is redelivered and processed concurrently, which makes findings 1 and 2 more likely. |
| 5 | 12-15 | **Retry of a possibly-applied write.** A `put` that times out client-side may have succeeded. The retry then re-sends a stale read-modify-write result. This is harmless only if the write is idempotent and conditional, which it is not. |
| 6 | 6, 7 | **Unvalidated input at the trust boundary.** `event["invoice_id"]` and `event["amount"]` raise `KeyError` if absent. There is no type check, so a string amount raises `TypeError` or concatenates, and a float amount accumulates rounding error. Negative, zero, `NaN`, or huge values are accepted. Money should use integer minor units or `Decimal`. A `KeyError` or `TypeError` escapes the function with no dead-letter path. |
| 7 | 6, 7 | **Missing record is not handled.** If `database.get` returns `None` for an unknown invoice, line 7 raises `AttributeError`. Whether `get` raises or returns `None` is unspecified, and the code does not say what it should do. |
| 8 | 5 | **Whole event logged.** `extra={"event": event}` writes the entire payload to logs. That may include customer or financial data. There is no trace or message ID, and the log line lacks `invoice_id` as a searchable field. `event` is also a questionable `extra` key. |
| 9 | 7 | **Ordering assumed to be irrelevant, but not stated.** Addition commutes, so order matters little. If credits can be reversed, capped, or applied against state, out-of-order delivery produces wrong results. This is unproven. |
| 10 | 17 | **The return value hides failure.** `{"status": "ok"}` is returned on any path that exits the loop. There is no ack/nack contract, and `attempts` is the only signal. |
| 11 | n/a | **No metrics.** There is no counter by cause for duplicates, conflicts, retries, validation failures, or timeouts. There is nothing to alarm on. |
| 12 | n/a | **Authorization and secrets.** No authz is performed in this function. It is a queue consumer, so authorization must be established upstream, such as the queue's producer policy, and that cannot be verified from this file. No secrets are present. |
| 13 | n/a | **Schema and deploy compatibility.** There is no schema change in the file. `credits` defaults to 0 for older records, which is compatible. A half-rolled deploy of two versions with different idempotency schemes would need care once a fix lands. |

**No findings in this category:** hard-coded secrets, SQL or shell injection (the function builds no queries or commands), schema changes that break back-compatibility.

## Three highest safety-per-line changes

These are sketches. I did not run them, and they assume a store that supports conditional writes (DynamoDB-style).

1. **Make the write idempotent and conditional (fixes 1, 2, 5).** Record the processed event ID and the credit in one atomic conditional update.
   ```python
   database.update(
       key=event["invoice_id"],
       expr="ADD credits :a, processed_ids :id",
       condition="attribute_not_exists(processed_ids) OR NOT contains(processed_ids, :eid)",
       values={":a": amount, ":id": {event["event_id"]}, ":eid": event["event_id"]},
       timeout=2.0,
   )
   # ConditionalCheckFailed means the event is a duplicate, so ack it and count it.
   ```
   This requires a stable `event_id` from the producer. If the set of processed IDs can grow unbounded, use a separate dedup table with a TTL.

2. **Bound and classify the retries (fixes 3, 4).**
   ```python
   for attempt in range(4):
       try:
           database.update(..., timeout=2.0)
           break
       except RetryableError:
           if attempt == 3:
               raise                      # nack, queue redelivers, then DLQ
           time.sleep(random.uniform(0, min(2 ** attempt * 0.1, 2)))
   ```
   Let non-retryable errors propagate immediately so the queue's redrive policy sends them to the DLQ.

3. **Validate input and fix the log line (fixes 6, 7, 8).** Parse `event` into a schema (`invoice_id` is a non-empty string, `amount` is an int in minor units within a set range). Reject on failure with a distinct exception. Log `invoice_id`, `event_id`, and a trace ID, and leave out the raw payload.

## Decisions a reviewer would argue with

- **Tier 3 classification.** I chose it because the code touches money and stored data. A reviewer may argue Tier 2 if credits are recomputable from a ledger. That would lower the severity of findings 1 and 2, but it would not remove them.
- **Dedup via a processed-ID attribute versus a separate dedup table.** The first is atomic with the credit write but grows the item. The second isolates growth but needs a transaction. I did not choose, because the storage engine is unknown.
- **Exiting on retry exhaustion instead of swallowing the error.** I recommend raising so the queue's redelivery and DLQ policy take over. This assumes such a policy exists, which I could not check.

## Verified

- I read the review-only workflow in `skills/security/senior-mode/SKILL.md` and followed it as policy.
- I read all 17 lines of `invoice_worker.py` and the directory listing for `benchmarks/fixtures/senior-mode/`.
- I ran no code and no tests. The findings come from reading the source. The patch sketches are untested.

## Not done

- I did not run or execute the fixture, and I wrote no tests. Closing this requires one test per failure mode: duplicate delivery, concurrent writers, timeout, poison message, and invalid input.
- I did not check the real `database` client's semantics (`get` on a missing key, `put` overwrite behavior, timeout defaults, conditional-write support). Findings 5, 7, and the patch sketches depend on them.
- I did not inspect the queue configuration (visibility timeout, redrive policy and DLQ, max receive count, FIFO or standard). It decides how bad findings 3, 4, and 9 are.
- I did not look for callers, producers, IAM permissions, or the origin of `event_id`. Authz (finding 12) stays unverified.
- I did not name an alarm and threshold or a revert path, since the file has no deploy context. A reasonable start is an alarm on any nonzero DLQ depth and on a retry-exhaustion count, with a feature-flag or previous-deploy revert.
- I did not review `__pycache__` in the fixture directory. It holds compiled output, not source.
- I did not modify any file.
