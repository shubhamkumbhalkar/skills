# Sample Output: Senior Mode Review

> Illustrative review of a queue consumer. File names and results are synthetic.

## Change

Add a worker that reads invoice events and writes a billing record.

## Tier

Tier 3. A duplicate or partial write can charge a customer twice. Blast radius is every invoice processed by the worker.

## Failure modes

- **The same event arrives twice.** Current code inserts a second record. Add a conditional write keyed by event ID and return the stored result on replay.
- **The database write succeeds and the process dies before acknowledgement.** The queue redelivers. The idempotency record must be committed with the billing write.
- **Two workers process the same invoice.** The read-then-write sequence races. Replace it with one conditional transaction.
- **The database is slow.** The client has no timeout. Add an explicit timeout below the queue visibility window and do not retry an unknown write result.
- **The payload is much larger than expected.** Validation has no size bound. Reject oversized line-item arrays before allocation.
- **A half-finished deployment runs old and new workers together.** Both versions must share the same event-key contract throughout the deployment window.

## Decisions

- Use the event ID as the idempotency key because the producer guarantees one stable ID per logical invoice event.
- Store the response beside the key so a replay returns the original result.
- Keep the old path behind `billing.consumer.v2` for rollback.

## Verified

```text
$ pytest -q tests/test_invoice_consumer.py
PASS, 17 tests

$ python tests/model_invoice_race.py
PASS, 5,000 schedules
```

The commands above are sample output. Replace them with real commands and results for an actual review.

## Not done

- No load test against the production-sized invoice distribution
- No regional failover test
- No alarm threshold chosen for replay conflicts
