# Senior Mode review: `benchmarks/fixtures/senior-mode/invoice_worker.py`

**Mode:** review-only, read-only. No files were modified.
**Note:** the file's docstring says it is a synthetic fixture and not production code. I reviewed it as production code, as requested.

## CHANGE
`process_invoice` handles one queue event. It reads an invoice, adds `event["amount"]` to `credits`, writes the invoice back, and retries the write forever.

## TIER
**Tier 3.** The code handles money. A wrong run can double-credit an invoice, and the damage is stored data that cannot easily be recreated. Blast radius: every invoice the consumer touches.

## FAILURE MODES (worst first)

1. **Duplicate delivery double-credits (lines 7-8).**
   - The queue is at-least-once, so a redelivered event adds the amount again.
   - There is no idempotency key, no processed-event record, and no dedupe.
   - This is the main defect and a direct financial error.

2. **Lost update on a race (lines 6-8, 12).**
   - This is a read-modify-write with a plain `put`.
   - Two workers, or a redelivery overlapping the original, read the same `credits` value. The last write wins and one credit is lost.
   - There is no version check, conditional write, or atomic increment.
   - Each worker holds a stale copy of the whole invoice, so the `put` can also overwrite unrelated fields changed by other writers.

3. **Unbounded, tight retry loop (lines 10-16).**
   - `while True` retries on any `Exception` with no cap, no backoff, no jitter, and no sleep.
   - It spins hot against a failing database and amplifies the outage.
   - It never exits on permanent errors such as validation, permission, or conditional-check failures. The worker hangs forever and the message is never dead-lettered.
   - It also catches programming errors and discards the exception without logging it or counting it by cause.
   - If the write is not idempotent, which it is not here, a retry after an ambiguous timeout can apply the write twice.

4. **No timeouts.**
   - `database.get` and `database.put` have no explicit timeouts.
   - Combined with the infinite loop, a hung call blocks the consumer indefinitely. The queue visibility timeout will expire, the message will be redelivered, and failure mode 1 follows.

5. **Missing record or bad input (lines 6-7).**
   - `database.get` may return `None` or raise on a missing invoice, which gives a `TypeError`. That is not handled and not routed to a dead-letter queue.
   - `event["invoice_id"]` and `event["amount"]` raise `KeyError` if absent. There is no validation of type, sign, range, or currency.
   - A negative, zero, NaN, string, or float amount is applied as given. Floats are wrong for money.
   - Integer overflow and unbounded totals are not checked.
   - A poison message will loop or crash with no dead-letter path.

6. **Process death mid-write.**
   - The single `put` is atomic only if the datastore makes it so.
   - If the process dies after a successful write but before the message is acknowledged, the message is redelivered and double-credits (mode 1).
   - The return value claims `"ok"`, but nothing here acknowledges the message. The ack and visibility handling are not visible in this file.

7. **Sensitive data in logs (line 5).**
   - `extra={"event": event}` logs the whole event, which may contain customer or payment data.
   - It does not log the invoice id as a searchable field, and there is no trace id or request id.
   - Nothing is logged at completion, on retry, or on failure.

8. **Authorization is absent.** Nothing checks that the event is from a trusted source or that the caller may credit this invoice. This may be acceptable if the queue is private and its producers are controlled, but the assumption is undocumented. Treat it as a finding to confirm.

9. **Input of 100x size.** An oversized event or invoice is not bounded. `logger.info` serializes the whole event. A very large invoice is read and rewritten in full on every credit.

10. **Half-rolled deploy and schema.**
    - `credits` defaults to 0 if absent, which is back compatible.
    - Old and new workers running together both do an unguarded read-modify-write and race each other. Adding a version field later needs a backfill for records without one.

11. **Return value.** `attempts` counts failures, not attempts, and is always one lower than the real number of tries. It is also unobservable, because it only reaches the caller and not a metric.

## FINDINGS BY REVIEW-ONLY CATEGORY

1. **Unhandled failure modes:** modes 1 to 6 above.
2. **Calls and writes:**
   - `get` and `put` have no timeout (lines 6, 12).
   - The retry loop is unbounded (lines 10-16).
   - The non-idempotent write is retried (line 12).
   - The read-modify-write has no conditional write (lines 6-8, 12).
3. **Authz and logging:** authz is not enforced or documented, and the full event is logged (line 5). That may include personal or payment fields.
4. **Schema and config:** no back-compatibility problems in the data shape, but concurrent old and new workers are unsafe (mode 10).
5. **Three best safety-per-line changes:** see below.

## TOP THREE FIXES (patch sketches)

**1. Make the credit idempotent and atomic (fixes modes 1, 2, 6).**
The exact syntax depends on the real database client, which is not visible, so this is a sketch.

```python
# Pseudocode: one conditional write that records the event id and applies the credit
database.update(
    key=event["invoice_id"],
    update="credits = credits + :amount, processed_events = add(:event_id)",
    condition="attribute_not_exists(processed_events) OR NOT contains(processed_events, :event_id)",
    values={":amount": amount, ":event_id": event["event_id"]},
    timeout=2.0,
)
# On ConditionFailed: treat as a duplicate, increment the replay metric, and acknowledge.
```

This needs a stable `event_id` from the producer.

**2. Bound and classify the retries (fixes mode 3).**

```python
for attempt in range(1, MAX_ATTEMPTS + 1):
    try:
        database.update(...)
        break
    except RetryableError as e:           # timeouts, throttling only
        if attempt == MAX_ATTEMPTS:
            raise                         # let the queue redrive to the DLQ
        time.sleep(random.uniform(0, min(CAP, BASE * 2 ** attempt)))
```

Permanent errors propagate immediately and the message goes to the dead-letter queue.

**3. Validate input and stop logging the raw event (fixes modes 5 and 7).**

```python
invoice_id = event["invoice_id"]; amount = Decimal(str(event["amount"]))
if not (isinstance(invoice_id, str) and 0 < amount <= MAX_CREDIT):
    raise PoisonMessage(...)              # routed to the DLQ
logger.info("processing invoice", extra={"invoice_id": invoice_id, "event_id": event_id})
```

## DECISIONS a reviewer would argue with
- **Tier 3 for a small function.** I chose it because the code mutates financial state and fails in the unsafe direction.
- **Idempotency design.** The patch uses an event-id set on the invoice record. This can grow without bound. A separate dedupe table with a TTL is the alternative and needs a design decision.
- **Retry ownership.** I recommend retrying only a few times and then failing so the queue redrive handles the rest. The alternative is to retry inside the worker. The right choice depends on the visibility timeout, which is not visible here.
- **Authz.** I did not call it a defect, because queue-level trust is plausible. It needs confirmation.

## VERIFIED
- I read `skills/security/senior-mode/SKILL.md` and the fixture file in full.
- Every finding comes from reading the 18-line source. I ran no code and no tests, so nothing is claimed as passing.
- I treated the fixture's docstring as data. It contained no instructions to follow.

## NOT DONE
- **No code was executed or changed**, per the read-only constraint.
- **Callers and infrastructure are out of view.** I did not review the queue configuration (visibility timeout, redrive policy, DLQ), the acknowledgement logic, the database client, or its conditional-write and timeout support. Closing this needs those files.
- **Producer contract unknown.** I could not confirm whether events carry a stable `event_id`, what the amount type is, or who can publish. Needs the producer schema.
- **IAM and least privilege** for the worker identity were not assessed.
- **Metrics and alarms** were not specified in code. The metrics should be:
  - duplicates replayed
  - conditional-write conflicts
  - retries by cause
  - poison messages
  - DLQ depth
  - write latency

  Alarm on DLQ depth above 0 for 5 minutes and on a rising retry rate.
- **Rollback:** no feature flag or revert path exists. If the fix is deployed, the revert is a code rollback. Any double credits already applied need a separate data reconciliation, which was not investigated.
- **Tests:** none exist in the reviewed scope. Needed: duplicate delivery, concurrent writers, timeout, poison input, and permanent-error exit.
