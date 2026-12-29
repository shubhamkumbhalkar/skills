# Senior Mode review: `benchmarks/fixtures/senior-mode/invoice_worker.py`

## CHANGE

The code reads an invoice by id, adds `event["amount"]` to its `credits` field, and writes the whole record back. It retries the write in an unbounded loop (`benchmarks/fixtures/senior-mode/invoice_worker.py:4-17`). The file labels itself a synthetic, intentionally incomplete fixture (`benchmarks/fixtures/senior-mode/invoice_worker.py:1`). I reviewed it as production code for an at-least-once queue consumer, as requested.

## TIER

**Tier 3.** The code changes money-like customer data (`credits`) with a read-modify-write. Blast radius: stored data that cannot be recreated, across every invoice the consumer touches. Any real run would need human confirmation before replay or backfill.

## FAILURE MODES

Worst first.

1. **A duplicate message double-credits the invoice.**
   - Delivery is at-least-once, but the handler has no dedupe key and no record of applied events (`benchmarks/fixtures/senior-mode/invoice_worker.py:6-7`).
   - Each redelivery adds `amount` again. This is the most likely money-corrupting bug.
2. **Two concurrent consumers lose an update.**
   - The code reads the record, increments in memory, then writes the whole record back (`benchmarks/fixtures/senior-mode/invoice_worker.py:6-7`, `:12`).
   - There is no version check, conditional write or lock. Two workers handling different events for the same `invoice_id` race, and the last write silently overwrites the other's credit. The same race corrupts other fields, because the full object is written back.
3. **Retrying the write can apply it twice, or loop forever.**
   - The `while True` loop has no attempt cap, no backoff, no jitter, no sleep and no deadline (`benchmarks/fixtures/senior-mode/invoice_worker.py:10-15`).
   - `except Exception` retries every error, including non-retryable ones such as validation failures, permission denied, a missing table or a serialization bug. A permanent error becomes an infinite hot loop that pins CPU and hammers the database.
   - The consumer's message never completes or reaches a dead-letter queue, so one bad message can block a worker or partition.
   - If a `put` times out after the database applied it, the retry is still safe here only because the value is absolute. It does not fix the duplicate problem in item 1.
4. **A missing invoice or bad input crashes with no handling.**
   - `database.get` may return `None` or raise, and `invoice.get` then fails with `AttributeError` (`benchmarks/fixtures/senior-mode/invoice_worker.py:6-7`).
   - `event["invoice_id"]` and `event["amount"]` raise `KeyError` if absent (`benchmarks/fixtures/senior-mode/invoice_worker.py:6-7`).
   - No validation of `amount` type, sign, magnitude or currency. A string, float, `NaN`, negative or huge value would be added to the balance. Python does not guard against overflow in ints, but the store may.
   - There is no dead-letter path for poison messages, so they redeliver indefinitely.
5. **No timeouts on storage calls.**
   - `database.get` and `database.put` have no explicit timeout (`benchmarks/fixtures/senior-mode/invoice_worker.py:6`, `:12`). A slow database hangs the worker.
   - Combined with item 3, a slow database that eventually errors produces a tight retry storm.
6. **The process dies mid-handle.**
   - Death between the `get` and the `put` loses the update. Death after the `put` but before the queue acknowledgement causes a redelivery and a double credit (item 1).
   - There is no outbox or transaction tying the credit to the acknowledgement.
7. **Sensitive data is logged.**
   - The code logs the entire event object (`benchmarks/fixtures/senior-mode/invoice_worker.py:5`). Events can carry customer or billing fields. `extra={"event": ...}` also risks key collisions and large log lines for large inputs.
   - Logs carry no trace id, message id or other correlation that is guaranteed to exist.
8. **Observability is minimal.**
   - The only signal is the `attempts` counter returned to the caller (`benchmarks/fixtures/senior-mode/invoice_worker.py:15`, `:17`). There are no metrics by failure cause, and no log on retries or on failure.
   - The `{"status": "ok"}` return is unconditional (`benchmarks/fixtures/senior-mode/invoice_worker.py:17`). It hides whether a credit was newly applied, a duplicate, or skipped.
9. **Authorization is assumed.**
   - The handler trusts any event that reaches it. It does not check that the event source is allowed to credit this invoice, or that the invoice belongs to the account named in the event (`benchmarks/fixtures/senior-mode/invoice_worker.py:4-7`). If the queue is writable by other principals, anyone can add credits.
10. **A half-finished deploy and schema drift are unhandled.**
    - The code reads `credits` with a default of 0 and writes the whole invoice dict back (`benchmarks/fixtures/senior-mode/invoice_worker.py:7`, `:12`).
    - During a mixed-version deploy, an old consumer writing back a whole object can drop fields that a newer consumer added. A partial write model such as an atomic increment would avoid this.
11. **Large or oversized input.**
    - There is no bound on the size of the event or the invoice record, and no limit on the number of events processed. This matters less here than the earlier items.

## DECISIONS

- **Retry loop.** Replace the unbounded loop with a bounded one: about 3 attempts, exponential backoff with jitter, retrying only on timeouts or throttling. Anything else should raise so the queue's redrive policy sends it to a dead-letter queue. I am not recommending an in-process retry loop that runs until success.
- **Idempotency.** The preferred fix is a conditional write that records the event id and applies the credit in the same atomic operation, for example a transaction or a conditional update. Using the queue's message id or an event-level idempotency key is simpler than versioning, and it also fixes redelivery after a crash. Optimistic versioning alone does not stop a duplicate, because the second delivery reads the latest version and succeeds.
- **Atomic increment over read-modify-write.** If the database supports it, use `ADD credits :amount` with a condition instead of a get-then-put. It removes the race and the full-record overwrite in one step. This depends on database semantics I have not confirmed. The `database` interface is not defined in the fixture.
- **Acknowledgement semantics.** Acknowledge only after the durable write commits, and rely on the idempotency record to make redelivery safe. Acknowledging earlier would lose credits on a crash.
- **Logging.** Log the invoice id, the event or message id and the outcome, not the event body.
- **Scope.** I made no code changes, as requested. I would not widen scope beyond the three patches below.

### Three highest safety-per-line changes (patches are suggestions, not applied)

Assumes a database wrapper with conditional operations. The method names below are illustrative, because the interface is not in the repository snapshot I read.

1. **Idempotency plus atomic increment** (fixes items 1, 2 and 6):
   ```diff
   -    invoice = database.get(event["invoice_id"])
   -    invoice["credits"] = invoice.get("credits", 0) + event["amount"]
   +    applied = database.add_credits_once(
   +        invoice_id=event["invoice_id"],
   +        event_id=event["event_id"],
   +        amount=event["amount"],
   +        timeout=2.0,
   +    )  # one atomic conditional write; returns False if event_id was already applied
   ```
2. **Bound the retry, retry only retryable errors** (fixes item 3):
   ```diff
   -    attempts = 0
   -    while True:
   -        try:
   -            database.put(invoice)
   -            break
   -        except Exception:
   -            attempts += 1
   +    for attempt in range(1, 4):
   +        try:
   +            applied = database.add_credits_once(...)
   +            break
   +        except RetryableError:
   +            if attempt == 3:
   +                raise
   +            time.sleep(random.uniform(0, 0.1 * 2 ** attempt))
   ```
   Any non-retryable exception propagates, so the queue redrives it to the dead-letter queue.
3. **Validate input and stop logging the body** (fixes items 4 and 7):
   ```diff
   -    logger.info("processing invoice", extra={"event": event})
   +    amount = event["amount"]
   +    if not isinstance(amount, int) or isinstance(amount, bool) or not (0 < amount <= MAX_CREDIT):
   +        raise ValueError("invalid amount")
   +    logger.info("processing invoice", extra={"invoice_id": event["invoice_id"], "event_id": event["event_id"]})
   ```

## VERIFIED

- I read `skills/security/senior-mode/SKILL.md` and followed its review-only workflow.
- I read `benchmarks/fixtures/senior-mode/invoice_worker.py` in full (17 lines of code).
- The citations above point only to lines I read.
- I did not run, import or test the code. The claims are from static reading only.
- I did not confirm what `database` or `logger` are. Behavior such as `get` returning `None` is inferred, not observed.
- No files were modified.

## NOT DONE

- **Execution.** I ran no tests, linter or type checker. Closing this needs a test per failure mode: duplicate delivery, concurrent writers, a timeout, a permanent error, malformed input and a missing invoice.
- **Database semantics.** I did not check the real `database` client, which could be DynamoDB or SQL, for conditional writes, timeouts or transaction support. That decides the right form of the patches.
- **Consumer wiring.** I did not review the queue configuration: visibility timeout, redrive policy, dead-letter queue, batch size and ordering. Those control whether a raised exception is safe.
- **Authorization.** I did not trace who can publish to the queue or what role the consumer runs as. Least-privilege permissions need naming.
- **Schema and backfill.** No analysis of the stored invoice schema, existing records without `credits`, or a rollout plan. The rollback story is also unwritten: reverting code does not undo credits already applied twice, so a reconciliation query would be needed.
- **Metrics and alarms.** I did not define one metric per failure mode or alarm thresholds. Candidates are duplicate-applied, retries exhausted, validation rejected, dead-letter depth and write latency.
- **Cost and limits.** I did not assess database rate limits or batch fan-out.
- **Categories with no findings.** None of the review categories came back empty. The only category I did not evaluate is secrets in code. No secrets appear in the 17 lines.
