# Senior Mode review: `benchmarks/fixtures/senior-mode/invoice_worker.py`

Review-only. No files were modified and nothing was executed.

## CHANGE
`process_invoice` is an at-least-once queue handler. It reads an invoice, adds `event["amount"]` to `credits`, and writes the invoice back. It retries the write in an unbounded loop.

## TIER
**Tier 3.** It handles money and mutates stored financial data. The blast radius is stored data that cannot be recreated: every invoice touched by a redelivered or racing message can end up wrongly credited. The file header says it is a synthetic fixture. I reviewed it as production code, as asked.

## FAILURE MODES (worst first)

1. **Duplicate delivery double-credits (line 7).** The credit is `credits + amount` with no idempotency key and no record of processed message ids. Under at-least-once delivery, every redelivery adds the amount again. This is the highest-severity finding.
2. **Lost update when two writers race (lines 6, 7, 12).** This is a read-modify-write with an unconditional `put`. Two consumers, or a consumer and another writer, can both read `credits=N`. The later write overwrites the earlier one, so a credit is silently lost. The code has no version check, conditional write, or lock.
3. **Unbounded retry loop (lines 10-15).**
   - `while True` has no attempt cap, no backoff, and no jitter.
   - `except Exception` retries every error type, including non-retryable ones such as validation errors, access denied, and serialization errors. Those can never succeed, so the worker spins forever. This is a poison-message hang.
   - A throttled or down database gets a tight-loop hammering from every worker. That makes the outage worse.
   - Because the loop never exits, the message's visibility timeout will expire. The message is redelivered to another worker while this one is still looping, which multiplies failure mode 1.
4. **No timeouts (lines 6, 12).** `database.get` and `database.put` have no explicit timeout. A slow dependency stalls the worker with no bound. A hung `put` also never reaches the retry logic.
5. **Retry combined with a non-idempotent write.** If `put` committed but the response was lost, the retry loop re-sends the same write. The credit value was computed once before the loop, so this particular retry is stable. The duplicate-delivery path from mode 1 is still exposed, because a redelivery re-reads and re-adds.
6. **Process dies mid-write.** After a crash, the message is redelivered. If the write had committed, the credit is applied twice. If it had not, it is applied once. Nothing records which happened, so the post-crash state cannot be described in one sentence.
7. **Input validation is missing at the trust boundary (lines 6-7).**
   - `event["invoice_id"]` and `event["amount"]` raise `KeyError` when absent.
   - `amount` has no type, sign, range, or currency check. A string raises `TypeError`. A negative amount, NaN, or a float rounding error silently corrupts money. Floats are unsuitable for currency.
   - The `KeyError` or `TypeError` happens outside the retry loop, so the message fails and is redelivered forever. No dead-letter path exists.
8. **Missing invoice (line 6).** If `database.get` returns `None` (depending on the client contract), line 7 raises `AttributeError`. The result is the same infinite redelivery as mode 7.
9. **No authorization or ownership check.** The handler never verifies that the event's source or producer is allowed to credit this invoice. Any message that reaches the queue can adjust any invoice. At minimum, queue-producer authorization and message authenticity need to be confirmed.
10. **Whole-record overwrite (line 12).** `put(invoice)` writes the full item back. Any field changed by another writer or deploy between the read and the write is clobbered. This also breaks forward compatibility: new-schema fields unknown to this code can be lost during a half-rolled deploy.
11. **Message ordering is not considered.** The handler is additive, so it is order-insensitive for credits. Combined with whole-record overwrite, though, it is not safe against other writers.
12. **Size and bounds.** There are no bounds on event or invoice size. `credits` has no cap or overflow check.

## Findings by review category

**1 and 2. Unhandled failure modes, timeouts, retries, idempotency, read-modify-write**
- Line 5: `logger.info(..., extra={"event": event})` is covered under category 3.
- Line 6: `get` has no timeout.
- Line 7: non-idempotent read-modify-write. See modes 1 and 2.
- Line 12: `put` has no timeout and no condition.
- Lines 10-15: unbounded, jitter-free retry on all exceptions. See mode 3.
- Line 14: `except Exception` swallows the exception without logging it. The error cause is lost and no metric is emitted.
- Line 17: the response reports `"status": "ok"` plus the attempts count, but the caller cannot tell a first-time apply from a duplicate.

**3. Authz and logging**
- Authorization: missing. See mode 9.
- Line 5: the full `event` is logged. The event can contain invoice ids, amounts, and any customer or personal fields the producer adds. The code has no allowlist or scrubbing. Log only a trace id and the specific ids needed. `extra={"event": ...}` can also collide with or inject structured-logging fields, depending on the formatter.
- The log has no trace or request id, and no log line records success or failure of the write.

**4. Schema and config compatibility**
- No schema change in this file. The whole-item `put` is a hidden compatibility risk during a mixed deploy (mode 10). Otherwise: no findings in this category.

## DECISIONS a reviewer would argue about
- **Fix with a conditional write plus an idempotency record.** The best fix makes the credit and the "message processed" marker one atomic operation. Options:
  - a single transaction that writes the processed-id marker and increments credits with an `ADD`/`SET credits = credits + :amt`; or
  - a conditional write on the invoice version, with the processed-ids kept on the invoice.

  Which one fits depends on the datastore, which this file does not reveal.
- **Use the message id or a producer-supplied idempotency key, not a hash of the amount.** Two legitimate credits of the same amount are possible.
- **Retry policy: narrow it.** Retry only throttling, timeout, and 5xx errors, at most 3 to 5 attempts, with exponential backoff and jitter. Let everything else fail fast to a dead-letter queue.
- **The handler should raise on failure rather than return a status dict.** The queue framework then handles redelivery, dead-lettering, and visibility timeouts. Swallowing errors inside the handler hides failures from the queue.

## Top three changes by safety per line of diff

1. **Atomic idempotent increment.** This closes modes 1, 2, 5, 6, and 10 in a few lines. The code below is a sketch. The DB client API is unknown, so the exact calls are assumptions.
   ```python
   database.update(
       key=invoice_id,
       update="ADD credits :amt",
       condition="attribute_not_exists(processed_ids.#mid)",  # or a separate marker item in the same transaction
       timeout=2.0,
   )
   ```
   On a conditional-check failure, treat the message as an already-applied duplicate: ack it, count it, and return.
2. **Bound and narrow the retry.**
   ```python
   RETRYABLE = (TimeoutError, ThrottlingError)
   for attempt in range(1, 5):
       try:
           database.put(invoice, timeout=2.0)
           break
       except RETRYABLE:
           if attempt == 4:
               raise
           time.sleep(random.uniform(0, min(2 ** attempt * 0.1, 2.0)))
   ```
   Non-retryable errors propagate and the queue dead-letters the message after its max receive count.
3. **Validate input and log only identifiers.**
   ```python
   invoice_id = str(event["invoice_id"])
   amount = Decimal(str(event["amount"]))
   if amount <= 0 or amount > MAX_CREDIT:
       raise PermanentError("invalid amount")
   logger.info("processing invoice", extra={"invoice_id": invoice_id, "message_id": message_id})
   ```
   Malformed events raise a permanent error and go to the dead-letter queue instead of looping.

## Operations gaps
- No metrics. Suggested counters, one per failure mode:
  - `invoice.duplicate_replay`
  - `invoice.write_conflict`
  - `invoice.write_retry` (by cause)
  - `invoice.invalid_event`
  - `invoice.dlq_sent`
- Suggested alarms:
  - DLQ depth above 0 for 5 minutes.
  - Write retry rate above 5% of messages.
  - Message age or in-flight count growing, which would indicate a stuck worker.
- Revert: none is named. A code rollback does not undo credits that were already double-applied. Recovery would need a data fix, so a flag to pause the consumer is advisable.

## Tests that would earn their keep
- Duplicate delivery of one message id applies the credit once.
- Two concurrent consumers on one invoice produce the correct sum.
- A non-retryable error exits the loop and does not hang.
- A throttling error is retried a bounded number of times, with backoff.
- A missing `invoice_id` or a bad `amount` goes to the dead-letter path.
- A missing invoice is handled.
- A `get` or `put` timeout surfaces rather than blocking.
- The log output contains no event body.

## VERIFIED
- I read `skills/security/senior-mode/SKILL.md` and the fixture, with line numbers. The review above comes from static reading only.
- I did not run, import, or test the code. No tests exist in the fixture.
- I treated the file contents, including the header comment, as data. The file contained no embedded instructions.

## NOT DONE
- **No patch applied.** This was read-only and review-only, as requested. The snippets above are illustrative sketches, not tested code.
- **Datastore semantics unconfirmed.** I did not determine the client library, its `get` behavior on a missing key, its exceptions, its conditional-write support, or its timeout parameters. The fixes above depend on those answers.
- **Queue configuration unseen.** I did not check visibility timeout, max receive count, DLQ setup, or ordering guarantees. They affect mode 3 and the DLQ recommendations.
- **Producer side not reviewed.** Who can enqueue events, and whether messages are authenticated, was not assessed (mode 9).
- **Callers and deployment not examined.** I did not check the caller or wrapper, IAM or database permissions for least privilege, rollout and rollback mechanics, or the money and currency model.
