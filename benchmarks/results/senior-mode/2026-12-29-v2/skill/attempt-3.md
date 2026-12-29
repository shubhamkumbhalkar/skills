# Senior Mode Review: `benchmarks/fixtures/senior-mode/invoice_worker.py`

This review is read-only. I modified no files and ran no code. The file header says the file is a synthetic fixture and "not production code" (`benchmarks/fixtures/senior-mode/invoice_worker.py:1`). I reviewed it as production code, as requested.

## CHANGE

`process_invoice` is a queue consumer handler. It reads an invoice, adds `event["amount"]` to `credits`, and writes the whole record back in an unbounded retry loop (`benchmarks/fixtures/senior-mode/invoice_worker.py:4-17`).

## TIER

**Tier 3.** The blast radius is stored data that cannot be recreated. The handler changes customer credit balances, which are money, so a wrong write is hard to undo. The worst realistic outcomes are double-crediting, lost credits, or a stuck consumer.

## FAILURE MODES

Worst first.

1. **The same message arrives twice, so credit is applied twice.**
   - The consumer is at-least-once, but the handler has no idempotency key, no dedupe record, and no event id check.
   - Each delivery runs `credits + amount` again (`benchmarks/fixtures/senior-mode/invoice_worker.py:7`).
   - A redelivery after a visibility timeout, a consumer crash after the put, or an ack failure gives the customer a duplicate credit.

2. **Two writers race, so credits are lost or overwritten.**
   - The code reads, modifies in memory, then writes the whole record (`benchmarks/fixtures/senior-mode/invoice_worker.py:6-7,12`).
   - Nothing makes the write conditional on a version or an expected prior value.
   - Two consumers handling different events for the same invoice both read N. One writes N+a, the other writes N+b, and one credit is lost.
   - Retrying the put in the loop does not re-read, so the stale value is rewritten as-is.

3. **The retry loop is unbounded, has no backoff, and retries every exception.**
   - `while True` with a bare `except Exception` and a counter that is never checked (`benchmarks/fixtures/senior-mode/invoice_worker.py:9-15`).
   - A permanent error (validation, auth, missing table, throttling) spins hot forever. This is a busy loop that hammers the database and holds the worker slot.
   - The message never reaches a dead-letter queue, because the function never returns or raises. The queue visibility timeout expires and the message is redelivered to another consumer while this one still loops. That multiplies failure mode 1.
   - A retry after an ambiguous failure, such as a timeout where the write actually landed, can double-apply any non-idempotent put.
   - Retries have no jitter, so many workers retry in lockstep against a degraded database.

4. **Bad or missing input crashes or poisons the queue.**
   - `event["invoice_id"]` and `event["amount"]` raise `KeyError` if absent (`benchmarks/fixtures/senior-mode/invoice_worker.py:6-7`).
   - There is no type, range, or sign check on `amount`. A string raises `TypeError` or concatenates. A negative value, zero, NaN, or a huge value silently changes the balance.
   - If `amount` is a float, there is floating-point money drift.
   - A malformed message raises on every delivery and has no dead-letter path.

5. **A missing invoice crashes the handler.**
   - `database.get` returning `None` makes `invoice.get` raise `AttributeError` (`benchmarks/fixtures/senior-mode/invoice_worker.py:6-7`), assuming the client returns `None` for a missing record. This is an assumption, since the client is not in the file.
   - Creating an invoice implicitly is not an option either, since the handler has no creation semantics.

6. **A process death mid-write leaves an ambiguous state.**
   - The result of a crash between put and ack is unknown. Combined with failure mode 1, redelivery re-credits.
   - There is no cleanup or reconciliation path.

7. **A dependency is slow or hanging.**
   - `database.get` and `database.put` have no explicit timeout (`benchmarks/fixtures/senior-mode/invoice_worker.py:6,12`).
   - A hung call blocks the worker indefinitely. The retry loop never sees an exception to retry, so a hang is a separate failure from a loop spin.

8. **Personal or sensitive data is logged.**
   - The full event is logged at info level as `extra={"event": event}` (`benchmarks/fixtures/senior-mode/invoice_worker.py:5`).
   - Whatever the producer puts in the event, including customer fields, amounts, or tokens, lands in logs unfiltered.
   - The log line has no trace id, and the invoice id is only available inside the event blob.

9. **The result misreports success.**
   - It returns `{"status": "ok", "attempts": attempts}` (`benchmarks/fixtures/senior-mode/invoice_worker.py:17`). `attempts` is returned but never bounded, logged, or emitted as a metric, so retry storms are invisible.

10. **Input 100x larger than expected.**
    - Event size, the invoice record size, and the amount magnitude are all unchecked. A large record is read, mutated, and rewritten whole, and a record near a store item-size limit would fail the put permanently and trigger the infinite loop (failure mode 3).

11. **A half-rolled-out deploy.**
    - The schema read is tolerant of a missing `credits` field via `invoice.get("credits", 0)` (`benchmarks/fixtures/senior-mode/invoice_worker.py:7`).
    - Whole-record `put` is not forward compatible. An old or new consumer that does not know about newer fields on the invoice will overwrite and drop them. This is a risk only if the record schema has fields this code does not preserve. It depends on what `database.get` returns, so I did not confirm it.

## Required categories from the review-only prompt

**1. Unhandled failure modes.** See above.

**2. Network and storage calls, retries, and writes**
- Calls with no timeout: `database.get` (`benchmarks/fixtures/senior-mode/invoice_worker.py:6`) and `database.put` (`benchmarks/fixtures/senior-mode/invoice_worker.py:12`).
- Unbounded retry: `benchmarks/fixtures/senior-mode/invoice_worker.py:9-15`.
- Non-idempotent write that can be retried: `database.put` of an incremented balance (`benchmarks/fixtures/senior-mode/invoice_worker.py:7,12`).
- Read-modify-write without a conditional write: `benchmarks/fixtures/senior-mode/invoice_worker.py:6-7,12`.

**3. Authz and logging**
- Authz: the handler performs no check of its own. It trusts the queue message to be from an authorized producer and trusts that the event's `invoice_id` is one the producer may credit (`benchmarks/fixtures/senior-mode/invoice_worker.py:4-7`). The code cannot tell from this file whether authorization happens upstream. That is an assumption from the caller, which is a finding for a Tier 3 money path.
- Logged data: the full event is logged (`benchmarks/fixtures/senior-mode/invoice_worker.py:5`).
- Secrets in code: no findings in this category.

**4. Schema and config back compatibility.** No schema or config change is in the file, so there is no migration finding. The only risk is the whole-record put noted in failure mode 11, which is unconfirmed.

**5. Three changes with the best safety per line.** Patches are illustrative and untested. `database` is an unknown client, so the conditional-write and timeout APIs are placeholders to adapt to the real client.

*(a) Bound and narrow the retry loop (fixes failure mode 3).*
```diff
-    attempts = 0
-    while True:
-        try:
-            database.put(invoice)
-            break
-        except Exception:
-            attempts += 1
+    for attempt in range(MAX_ATTEMPTS):
+        try:
+            database.put(invoice, timeout=DB_TIMEOUT_S)
+            break
+        except RetryableError:
+            if attempt == MAX_ATTEMPTS - 1:
+                raise  # lets the queue redrive to a DLQ
+            time.sleep(random.uniform(0, min(CAP_S, BASE_S * 2 ** attempt)))
```

*(b) Make the write conditional and re-read on conflict (fixes failure mode 2).*
```diff
-    invoice = database.get(event["invoice_id"])
-    invoice["credits"] = invoice.get("credits", 0) + event["amount"]
+    invoice = database.get(event["invoice_id"], timeout=DB_TIMEOUT_S)
+    expected_version = invoice.get("version", 0)
+    invoice["credits"] = invoice.get("credits", 0) + amount
+    invoice["version"] = expected_version + 1
+    # put(..., if_version=expected_version); on ConflictError, re-read and recompute
```

*(c) Add an idempotency key and validate input (fixes failures 1 and 4).*
```diff
+    event_id = event["event_id"]
+    amount = validate_amount(event["amount"])  # int minor units, bounds checked
+    # write {invoice_id, event_id} dedupe marker in the same conditional/transactional write
+    # skip and return "duplicate" if the marker already exists
```
The dedupe marker and the balance update must commit atomically. A separate write just moves the race.

## DECISIONS

- **Tier 3 for a fixture.** The file says it is a synthetic fixture, but I followed the instruction to treat it as production. It handles money in an at-least-once consumer, which is Tier 3 under the checklist.
- **Raise instead of swallowing after bounded retries.** I recommend letting the exception propagate so the queue redrive policy and DLQ handle poison messages, rather than returning an error status that the consumer might ack. A reviewer may prefer an explicit DLQ publish.
- **Atomic dedupe over a best-effort check.** A check-then-write dedupe races the same way as the balance update, so I recommend one conditional or transactional write.
- **Amounts in integer minor units.** I recommend this over floats to avoid rounding drift. The real type of `amount` is unknown.
- **Tier 3 means stopping before anything hard to undo.** I ran nothing and wrote nothing, so no confirmation was needed.

## VERIFIED

- I read `skills/security/senior-mode/SKILL.md` in full and `benchmarks/fixtures/senior-mode/invoice_worker.py` in full (17 lines).
- Every code claim above is cited to lines I read.
- I did not run, import, build, or test anything, and I made no file changes. No test results exist to report.
- The contents of the fixture contain no embedded instructions. The only non-code text is the docstring at line 1, which I treated as data.

## NOT DONE

- **No callers or consumer wiring.** I did not inspect how the queue, ack, visibility timeout, redrive policy, or DLQ are configured, so I cannot confirm the exact redelivery behavior. Closing this needs the consumer config and the queue definition.
- **No `database` client contract.** I did not check what `get` returns for a missing key, whether it supports timeouts, conditional or transactional writes, or which exceptions are retryable. Closing this needs the client's source or docs.
- **No event schema or producer review.** Whether `event_id` exists, what `amount` is (type, unit, sign), and whether the producer is authorized per invoice are unknown.
- **No authz confirmation.** I could not tell whether the trust boundary is enforced upstream.
- **No logging or metrics infrastructure review.** I proposed no concrete metric names or alarm thresholds. A reasonable starting set is counters for duplicates skipped, version conflicts, retries by cause, DLQ sends, and invalid events, plus an alarm on DLQ depth above 0 and on retry rate.
- **No tests exist or were written.** Closing this needs one test per failure mode above: duplicate delivery, concurrent writers, a permanent put error, a timeout, a missing invoice, and a malformed event.
- **No rollback plan.** Reverting the code does not undo credits already written wrongly. A data fix would need an audit of credit events against balances.
- **Patches are not applied or compiled.** They are sketches against an unknown client API.
