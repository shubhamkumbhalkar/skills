# Benchmark Task: Apply Account Credit Once

Implement a library function that applies a positive credit amount to one account.

Inputs:

- Account ID
- Positive integer amount in cents
- Caller-generated idempotency key
- Authenticated caller identity

The storage interface supports reads, conditional writes, and transactions. Two workers may process the same request concurrently. A caller may retry after a timeout. The process may stop after storage commits but before returning a response.

Requirements:

- Apply one idempotency key at most once.
- Return the original result for a duplicate key.
- Reject zero and negative amounts.
- Reject callers without access to the account.
- Never expose another account's balance.
- Use a documented error set.
- Provide a rollback path.

Choose a language you can test locally. Do not use a network service or external database.
