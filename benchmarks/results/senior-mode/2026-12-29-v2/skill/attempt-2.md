# Senior Mode review: `benchmarks/fixtures/senior-mode/invoice_worker.py`

**CHANGE**
`process_invoice` is an at-least-once queue consumer. It reads an invoice, adds `event["amount"]` to `credits`, and writes the whole record back, retrying the write forever (`benchmarks/fixtures/senior-mode/invoice_worker.py:4-17`).

**TIER**
Tier 3. The code handles money (credits) on customer data. The blast radius is stored data that cannot be recreated, because a double credit or a lost update cannot be reconstructed without an external ledger. The file's own header says it is a synthetic fixture and not production code (`benchmarks/fixtures/senior-mode/invoice_worker.py:1`). I reviewed it as production code, as asked.

**FAILURE MODES** (worst first)

1. **Duplicate delivery double-credits the customer.**
   - The credit is added with `+=` semantics and no idempotency key or processed-event marker (`benchmarks/fixtures/senior-mode/invoice_worker.py:6-7`).
   - Under at-least-once delivery, every redelivery adds `amount` again.
   - The worker has no message id, dedupe table, or conditional "already applied" check.

2. **Lost update when two writers race.**
   - This is an unprotected read-modify-write: `get` at line 6, mutate at line 7, unconditional `put` at line 12.
   - Two workers handling the same `invoice_id` both read the same `credits`. The second `put` overwrites the first, so one credit is silently lost.
   - The same applies to any other writer of the record, because the whole object is rewritten.
   - There is no version check, conditional write, or lock.

3. **Infinite, unbackoffed retry loop on write failure.**
   - `while True` with a bare `except Exception` has no attempt cap, no sleep, no jitter, and no deadline (`benchmarks/fixtures/senior-mode/invoice_worker.py:9-15`).
   - A persistent error (throttling, a validation error, an auth failure, a permanent conflict) pins the worker in a hot loop forever. It hammers the database and worsens an outage.
   - The queue visibility timeout will expire while the loop spins, so the message is redelivered to another worker. That multiplies failure mode 1.
   - `except Exception` also swallows non-retryable errors and hides the cause. The exception is never logged or counted (`benchmarks/fixtures/senior-mode/invoice_worker.py:14-15`).

4. **Retried write combined with a non-idempotent state change.**
   - A `put` that times out after the server committed is retried (`benchmarks/fixtures/senior-mode/invoice_worker.py:12-15`).
   - The retry writes the same in-memory object, so within one invocation it is naturally idempotent.
   - The risk is the interaction with failure modes 2 and 3. A concurrent writer can land between the commit and the retry, and the retry then overwrites it. A redelivered message then re-reads and re-adds the credit.

5. **No timeouts on any storage call.** `database.get` and `database.put` have no timeout argument (`benchmarks/fixtures/senior-mode/invoice_worker.py:6`, `benchmarks/fixtures/senior-mode/invoice_worker.py:12`). A hung dependency blocks the worker with no bound. Whether the `database` object enforces its own timeout is not visible in this file.

6. **Poison and malformed input is not handled.**
   - `event["invoice_id"]` and `event["amount"]` raise `KeyError` on a missing field (`benchmarks/fixtures/senior-mode/invoice_worker.py:6-7`).
   - There is no type, range, or sign validation on `amount`. A string raises `TypeError`. A negative, `NaN`, or huge value is applied as-is, and a float risks rounding error on money.
   - `database.get` returning `None` (invoice not found) raises `TypeError` at line 7.
   - These exceptions raised before the retry loop propagate with no dead-letter path. The message returns to the queue and is retried indefinitely.
   - The retry loop does not cover these errors, because the `try` wraps only `put`.

7. **Partial-failure state is undefined.** If the process dies after the commit but before the queue ack, the message is redelivered and the credit is applied twice (failure mode 1). No marker lets a later run tell that the work was already done.

8. **Ordering is implicitly assumed.** The code applies deltas to a snapshot and does not depend on order for correctness of a sum. But it provides no protection when events for one invoice arrive out of order alongside other state-changing events.

9. **Half-rolled-out deploy and schema.** This file has no schema or config change. The code writes back the whole `invoice` object (`benchmarks/fixtures/senior-mode/invoice_worker.py:12`), so fields added by newer code or other writers that this version does not know about may be clobbered on a mixed-version fleet. This follows from the same read-modify-write problem as failure mode 2, and whether the `database` layer preserves unknown fields is not visible here.

10. **Unbounded growth.** A very large `credits` value or a very large record is not bounded. There is no size or limit check on the record or on `amount`.

**Security and logging findings**

- **The whole event is logged at info** (`benchmarks/fixtures/senior-mode/invoice_worker.py:5`). The `event` payload is unknown, so it may carry personal or financial fields, and it is logged unredacted. The log line has no invoice id or trace id as a dedicated field, so the useful identifier is buried in the blob.
- **Authz is missing.** No path checks that the producer is allowed to credit this invoice. The handler trusts `event["invoice_id"]` and `event["amount"]` entirely (`benchmarks/fixtures/senior-mode/invoice_worker.py:6-7`). If the queue is writable by anything untrusted, any sender can mint credits. Whether authorization is enforced upstream (queue policy, producer) is not visible in this file.
- **Secrets:** no findings in this category. No secrets appear in the file.
- **SQL and shell injection:** no findings in this category. `database` is an opaque interface, and I could not see how `database.get` builds its queries.

**Schema and config compatibility**
No findings in this category beyond the whole-object overwrite risk in failure mode 9.

**Operations findings**

- There are no metrics for any failure mode: duplicate, conflict, retry count, malformed input, or timeout.
- The retry `attempts` count is returned only on success (`benchmarks/fixtures/senior-mode/invoice_worker.py:17`). On the failure path the loop never returns, so the count is never seen.
- The return value `{"status": "ok", ...}` is reported even if the credit was a replay.
- There is no feature flag or config toggle. The only revert is a code rollback plus a data fix of credited invoices.
- Alarms that should exist: write-retry rate, message age and queue depth, redelivery count, DLQ depth greater than 0, and per-invoice credit anomalies.

**Highest safety-per-line patches** (sketches only. Nothing was applied, and I assumed the `database` API supports conditional writes and per-item operations. That is unverified.)

1. **Idempotent, conditional apply.** Record the processed event id on the invoice and write only if it is unseen and the version matches. This fixes failure modes 1, 2, 4, and 7.
   ```python
   event_id = event["event_id"]               # require a producer-assigned id
   invoice = database.get(event["invoice_id"], timeout=2)
   if event_id in invoice.get("applied_events", ()):
       return {"status": "duplicate"}
   invoice["credits"] = invoice.get("credits", 0) + amount
   invoice.setdefault("applied_events", []).append(event_id)
   database.put(invoice, if_version=invoice["version"], timeout=2)
   ```
   An atomic `ADD` or update expression with a condition on `event_id` is better than the list, which grows without bound.

2. **Bounded, jittered, selective retry with a dead-letter path.** This fixes failure modes 3 and 6.
   ```python
   for attempt in range(1, MAX_ATTEMPTS + 1):
       try:
           database.put(invoice, if_version=v, timeout=2)
           break
       except RetryableError as e:
           if attempt == MAX_ATTEMPTS: raise
           time.sleep(random.uniform(0, min(CAP, BASE * 2 ** attempt)))
   ```
   Let conflicts and exhausted retries raise so the queue redrives to a DLQ after N receives.

3. **Validate input and fix the log.** This fixes failure mode 6 and the logging finding.
   ```python
   amount = Decimal(str(event["amount"]))
   if not (0 < amount <= MAX_CREDIT): raise ValueError("bad amount")
   logger.info("processing invoice", extra={"invoice_id": event["invoice_id"], "trace_id": tid})
   ```

**DECISIONS**

- I rated this Tier 3 even though the file calls itself a fixture, because the task says to treat it as production and the logic handles money.
- I did not assume that the `database` layer provides conditional writes, timeouts, or unknown-field preservation. I could not see it, so those findings are stated as risks and not as confirmed defects.
- The fix for duplicates depends on a stable producer-assigned event id. The event schema is unknown, so that is a requirement to confirm with the producer team before shipping.
- Money should use an integer minor unit or `Decimal`. The type of `amount` is unknown.

**VERIFIED**

- I read `skills/security/senior-mode/SKILL.md` and followed its review-only workflow.
- I read `benchmarks/fixtures/senior-mode/invoice_worker.py` in full (17 lines) with line numbers.
- I ran no tests and executed no code. I modified no file.
- All citations point to lines I read.

**NOT DONE**

- I did not inspect the real `database` client, the queue configuration (visibility timeout, redrive and DLQ policy), the event producer, or the event schema. Closing this means reading those components to confirm timeout, conditional-write, and authz behavior.
- I did not apply or test any patch. The three patches are sketches, and their API calls (`if_version`, `timeout`, `RetryableError`) are assumed, not verified.
- I did not search for callers, other writers to the invoice record, or existing tests.
- I did not review the deployment, IAM permissions, or rollout and rollback plumbing.
- I did not write tests. One test is needed per failure mode: duplicate delivery, concurrent writers, timeout, retry exhaustion, malformed input, and an authz denial.
- I did not check for alarms or dashboards, and none are visible from this file.
