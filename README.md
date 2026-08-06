# QuickTill — Zero-Downtime Blue-Green Deployment

A minimal checkout app deployed using a blue-green pattern on Azure App Service, with a fully
automated CI/CD pipeline that only promotes a new version to production after it passes a live
health check.

## The problem this solves

QuickTill is meant to represent an online checkout add-on that runs live customer checkouts
continuously — there is no maintenance window. The requirements:

- New versions must be able to ship quickly, right up to a deadline.
- Customers must never see downtime, or a broken version, even briefly.
- Every release must be repeatable and automated — not a manual, one-off process.

See [`docs/phase0-worksheet.md`](docs/phase0-worksheet.md) for the full design reasoning behind
the approach below.

## How it works

The app runs in two environments at once:

- **Production slot** — what real customers hit: `https://quicktill-rejoice20.azurewebsites.net`
- **Staging slot** — a private copy, not visible to customers: `https://quicktill-rejoice20-staging.azurewebsites.net`

A new release is deployed to staging only. It is checked against `GET /health`, which verifies the
app is running *and* can reach its database — not just that the process started. Only if that check
passes does an Azure slot swap happen, instantly switching which slot is "production" with no
process restart and no window of downtime. If anything is discovered broken after the swap, the
previous version is still intact in the other slot and the same swap command performs an instant
rollback.

## Application

- `GET /` — checkout page; shows the current deploy color and version, useful for visually
  confirming which version is live during a demo
- `POST /checkout` — places a mock order, writes to a SQLite database
- `GET /health` — health check; returns `200 healthy` only if the database is reachable, `500
  unhealthy` otherwise

## CI/CD pipeline

Defined in [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml). On every push to `main`:

1. **Build & push** — builds the Docker image, tags it with the exact Git commit SHA (never
   `latest`), pushes to Docker Hub
2. **Deploy to staging** — points the staging slot at the new image; production is untouched
3. **Health check gate** — calls staging's `/health`; if it does not report healthy, the pipeline
   stops here and nothing below it runs
4. **Swap to production** — only reached if the health check passed; performs the zero-downtime
   slot swap

A manual rollback can also be triggered from the **Actions** tab using `workflow_dispatch` with
`rollback: true`, which swaps the slots back without deploying new code.

## Versioning strategy

Images are tagged with the Git commit SHA that produced them (e.g.
`rejoicee/quicktill:<commit-sha>`), so at any moment it's possible to know exactly which commit is
running in which slot by checking the app's current settings against the Docker Hub tag list — no
guessing based on a mutable `latest` tag.

## Local development

```bash
docker build -t quicktill:local .
docker run -p 8080:8080 quicktill:local
```
Then visit http://localhost:8080

## Deployment infrastructure

Provisioned via [`deploy/provision.sh`](deploy/provision.sh) (Infrastructure as Code — repeatable,
not manual portal clicks). Creates the resource group, App Service plan (Standard S1, required for
deployment slots), the web app, and the staging slot.

## Documentation

- [`docs/phase0-worksheet.md`](docs/phase0-worksheet.md) — health check definition, swap/rollback
  sequence, failure-mode brainstorm
- [`docs/incident-report.md`](docs/incident-report.md) — a real incident encountered and resolved
  during this project: a misconfigured database path that crashed the staging slot, why the design
  contained the blast radius to staging only, and what would be improved
