# Asynchronous Playwright Web Monitor

Containerized Python & **Playwright (AsyncIO)** monitoring service that watches dynamic web pages, tracks changes via SHA-256 snapshot diffing, exports CSV reports, and dispatches optional JSON webhook alerts.

## Architecture

```text
targets.json ──▶ scraper.py (AsyncIO + Headless Chromium, bounded concurrency)
                      │
                      ▼
                 state.py (SHA-256 diff vs. data/state.json)
                      │
          ┌───────────┴───────────┐
          ▼                       ▼
   latest_snapshot.csv      Webhook Alert (JSON POST)
```

## Quickstart (No Browser Setup Needed)

Verify change detection and CSV export on synthetic data:

```bash
python cli.py demo
```

## Live Scraping & Scheduled Monitoring

```bash
pip install -r requirements.txt
playwright install chromium
python cli.py run --targets targets.example.json
```

Run continuously via Docker Compose:

```bash
cp .env.example .env
docker compose up -d --build
```

## Tests

```bash
python -m unittest discover -s tests -v
```
