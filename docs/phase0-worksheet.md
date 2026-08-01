# Phase 0: Design Worksheet — QuickTill Zero-Downtime Blue-Green Deployment

## 2.1 Health check definition

QuickTill exposes a dedicated health-check endpoint: `GET /health`.

- **What it checks:** the endpoint confirms the app process is running *and* attempts a real
  query against the app's database (`SELECT 1`). It does not simply return "OK" unconditionally.
- **Success response:** HTTP 200, body:
  `{"status": "healthy", "version": "...", "color": "...", "database": "reachable"}`
- **Failure response:** HTTP 500, body:
  `{"status": "unhealthy", "error": "..."}`

**Why the database specifically, and not just "did the app start":** an app process can boot
successfully (listening on its port, able to respond to a basic ping) while still being unable to
serve real customers — for example if the database file is missing, the disk is full, or a
permissions issue prevents writes. If the health check only confirmed the process was running, a
broken-but-"alive" version could still pass and get swapped into production, and the first real
customer to click "Buy" would hit a failed checkout. Checking the database specifically tests the
dependency that the core customer transaction (placing an order) actually relies on, rather than
just proving a container exists.

## 2.2 Swap and rollback sequence

The deployment follows this order:

1. New code is pushed to GitHub.
2. A new Docker image is built from that code and tagged with a specific version (see repo
   README for the tagging strategy).
3. The new image is deployed to a private, hidden slot ("staging" / green). Live customer
   traffic is not routed here — nobody sees this version yet.
4. The `/health` endpoint is checked against the staging slot.
5. **If the health check passes:** traffic is automatically swapped so customers now hit the new
   version. The previous version remains intact in the other slot, untouched.
6. **If the health check fails:** the swap does not happen. Customers continue to be served by
   the existing (old) version, and the deploy is flagged as failed. This is the automatic
   rollback path — it never actually enters production in the first place.
7. **If a problem surfaces after the swap** that the health check didn't catch, the previous
   version is still sitting in the other slot untouched, so rolling back means manually swapping
   back to it. This is treated as a manual rollback, since it requires a human judgment call that
   something is wrong post-swap.

## 2.3 Failure-mode brainstorm

Even with the process above in place, at least three specific ways things could still go wrong:

1. **The health check tests the wrong thing.** QuickTill's `/health` endpoint confirms the
   database is reachable, but it never exercises the actual checkout code path (`POST
   /checkout`). A bug that breaks checkout specifically — without breaking the database
   connection itself — would not be caught by this health check, and would only surface once real
   customers tried to buy something.
2. **The health check passes under no load, but the new version can't handle real traffic.**
   The check runs against a quiet staging slot with no real customer volume. A version that
   works fine in that condition could still fail once it's swapped into production and hit with
   full customer traffic (e.g. resource limits, concurrency bugs) — conditions the health check
   never simulated.
3. **A small timing gap during the swap itself.** Even with a slot-swap mechanism designed for
   zero downtime, if the swap takes even a few seconds to fully propagate, a request that lands
   in that exact window could still see an error. This is rare, but it's a real edge case that a
   "zero-downtime" design has to account for, not assume away.