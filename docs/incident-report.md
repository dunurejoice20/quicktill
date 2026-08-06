# Incident Report — QuickTill Blue-Green Deployment

## Symptom

While testing the deployment gate, the staging slot (`quicktill-rejoice20-staging.azurewebsites.net`)
began returning a generic Azure `503 Service Unavailable` error page on every request, including
`GET /health`. This was observed directly via `curl` against the staging URL, which returned raw
HTML instead of the expected JSON health response.

## Investigation trail

1. **Checked the deployed image and settings.** The staging slot had just been reconfigured with a
   new `DB_PATH` app setting pointing at `/no-such-folder/quicktill.db`, as part of a deliberate
   test to confirm the health check could genuinely fail. This ruled in the app setting change as
   the likely trigger.
2. **Checked Azure's container startup logs** via `az webapp log tail`. The logs showed the
   container repeatedly failing to start, with the underlying cause traced to the database
   initialization step failing because the target directory did not exist.
3. **Checked whether this was a `/health`-endpoint-specific failure or a whole-app failure.** Since
   even the homepage (`/`) also returned the 503 page, this ruled out "just the health check is
   reporting unhealthy" and confirmed the entire application process was crashing on startup,
   before any request handling logic (including `/health`) could even run.
4. **Checked production** (`quicktill-rejoice20.azurewebsites.net`) throughout. It continued to
   respond normally and served the currently live version without interruption, confirming the
   failure was fully contained to the staging slot.

## Root cause

The application's database setup (`init_db()`) runs at process startup with no error handling
around it. Pointing `DB_PATH` at a directory that does not exist caused SQLite to fail immediately,
which crashed the entire application process before it could bind to a port or answer any request
— not just `/health`, but every route.

## Fix

The `DB_PATH` app setting on the staging slot was reverted to a valid, writable path
(`/tmp/quicktill.db`). After the container restarted, `GET /health` on staging returned
`{"status": "healthy", "database": "reachable", ...}` again, confirmed via `curl`, and the app's
homepage and checkout flow were manually re-verified as working.

**Before:** `curl .../health` → generic Azure 503 HTML error page.
**After:** `curl .../health` → `{"status":"healthy","database":"reachable","version":"4.0.0","color":"green"}`.

## Design reflection

This incident exposed a real gap between what the health check was designed to catch and what it
actually could catch. The check was written to detect a *reachable-but-broken* database connection
— it assumes the app is running and simply asks it a question. It was never designed to handle the
case where the app fails to start at all. In this incident, the failure happened one layer earlier
than the check could reach, so the "unhealthy" response we expected to see never had the chance to
render — Azure's platform-level 503 page appeared instead of our own JSON response.

The blue-green design made this failure *less dangerous*, even though it didn't make it more
catchable: because the broken version was isolated to the staging slot, real traffic on production
was never affected, and the mistake was safe to make. If the same misconfiguration had been pushed
directly to a single, non-slotted environment, customers would have seen the 503 page directly.

What I would change about the design, not just the fix: wrap startup-critical steps like database
initialization in their own error handling so a failure produces a clear, logged failure message
rather than a full process crash, and add a pipeline step that checks for a valid HTTP response
*before* trusting `/health`'s JSON body — so a total startup failure is caught and reported the same
way a "database unreachable" failure is, rather than surfacing as a generic platform error page.

*Secondary note:* during initial Azure provisioning (before this incident), the subscription
returned a `0` VM quota limit for Standard-tier App Service plans across every region tested
(`eastus`, `westus2`, `centralus`, `uksouth`), which blocked deployment entirely until a quota
increase request was approved. This was resolved by requesting additional quota through the Azure
Portal and switching to the `southafricanorth` region, where the request was approved. This was not
a design flaw in the application itself, but it is a real constraint worth planning for: any
production rollout plan should budget time for quota approval as a dependency, not assume
infrastructure will provision on the first attempt.
