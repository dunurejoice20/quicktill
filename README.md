# QuickTill

Minimal checkout demo app used for the Zero-Downtime Blue-Green Deployment capstone project.

- `GET /` — checkout page, shows deploy color + version (for demoing the swap visually)
- `POST /checkout` — places a mock order (writes to a local SQLite DB)
- `GET /health` — health check endpoint; confirms the app can reach its database

## Run locally with Docker

```bash
docker build -t quicktill:local .
docker run -p 8080:8080 quicktill:local
```

Then open http://localhost:8080
