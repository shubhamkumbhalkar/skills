# Sample Output: Zero-Downtime Migration Plan

> Illustrative plan for moving customer preferences from a legacy table to a new service-owned store.

## Goal

Move reads and writes to the new store with no customer-visible downtime and a rollback at every phase.

## Invariants

- Every accepted preference update is readable after the write returns.
- A customer's latest version wins.
- Old and new application versions can run together during deployment.
- Rollback never requires deleting customer data.

## Phases

| Phase | Write path | Read path | Gate | Rollback |
|---|---|---|---|---|
| 0. Instrument | Legacy only | Legacy only | Baseline write rate, read rate, error rate, and data shape measured | No change |
| 1. Expand schema | Legacy only | Legacy only | New store and version field deployed, no traffic | Remove unused resources |
| 2. Dual write | Legacy first, then new store | Legacy only | New-write success above target, failures queued for repair | Disable second write |
| 3. Backfill | Dual write | Legacy only | Backfill is resumable, rate limited, and reconciled by customer ID and version | Pause backfill, keep both stores |
| 4. Shadow read | Dual write | Legacy response, compare new result asynchronously | Mismatch rate below target for seven days | Disable shadow comparison |
| 5. Canary read | Dual write | New store for 1 percent, then 5, 25, 50, and 100 percent | Error, latency, and mismatch guards pass at each step | Set read percentage to zero |
| 6. New primary | New store first, legacy copy retained | New store | Seven days with no guard breach | Restore legacy-first writes and reads |
| 7. Contract | New store only | New store | Retention window passed, rollback decision approved | Restore from retained legacy snapshot if still available |

## Reconciliation

For each customer ID, compare version, normalized value, and update timestamp. Report missing rows, stale versions, and conflicting values separately. Never repair a conflict by overwriting the newer version.

## Rate limits

Backfill starts below 5 percent of the new store's measured write capacity. It pauses automatically when live-request latency or throttling crosses the agreed guard.

## Required alarms

- Dual-write failure rate
- Repair queue age and depth
- Shadow-read mismatch rate
- New-store read errors and latency
- Backfill throttle count

## Rollback owner

The migration owner can change read and write flags without a code deployment. Any rollback that requires data repair stops the migration and opens an incident review.
