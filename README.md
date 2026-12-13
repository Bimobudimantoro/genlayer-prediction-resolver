# Prediction Resolver

A standalone GenLayer Intelligent Contract that resolves prediction markets
from public evidence, with no centralized resolver and no external oracle.

## Why this needs GenLayer

A normal smart contract cannot read a source page and decide whether a
natural-language question came true. A centralized resolver can, but every
participant must trust that one operator. GenLayer is the adjudication layer
for exactly this gap: validators fetch the agreed source, apply the written
resolution criteria with their LLMs, and commit one outcome on-chain under
the equivalence principle, with an appeal path instead of a trusted admin.

## How it works

1. `create_market(question, criteria, source_url)` fixes the question, the
   resolution rule, and the evidence source before anyone takes a side.
2. `place_position(market_id, side, amount)` records a `YES` or `NO`
   position in points, tied to the caller's address. Points are accounting
   units for the payout calculation, not transferred GEN.
3. `resolve(market_id)` fetches the source with `gl.nondet.web.render`,
   has validators judge it against the criteria, and stores `YES`, `NO`, or
   `UNRESOLVED` plus a one-sentence reason under
   `gl.eq_principle.prompt_comparative`. Resolution runs once; a resolved
   market cannot be resolved again, and positions close at resolution.
4. `get_market(market_id)` exposes the shared outcome and pool totals.
5. `payout_for(market_id, address)` returns the pro-rata point payout for a
   winning position, or a full refund if the market is `UNRESOLVED`.

## Contract

- File: `prediction_resolver.py`
- GenVM: v0.4.0, runner `py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0`
- Constructor: no arguments
- Write: `create_market`, `place_position`, `resolve`
- View: `get_market`, `payout_for`, `total_markets`

## Checks done before deployment

- Python syntax compile: passed.
- `genvm-lint lint`: passed (3 checks).
- The `prompt_comparative` principle is passed positionally, matching this
  SDK, after a live call on Studio Next exposed the keyword form as invalid.
