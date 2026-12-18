# Pharmora Sync Agent

Lightweight local Windows / cross-platform folder watcher that monitors your billing software export folder (e.g., `D:\Marg\Export\Stock`) and uploads new or updated `.csv` / `.xlsx` exports to Pharmora (`POST /api/v1/ingest/csv`) with `X-API-Key` authentication, SHA-256 deduplication, rotating logs, and exponential backoff retry.

## Quick Start

```powershell
pip install -r sync_agent/requirements.txt
python sync_agent/agent.py --watch-dir "D:\Marg\Export\Stock" --api-url "http://127.0.0.1:8000" --api-key "mnx_your_key"
```

Run a one-shot sync check:

```powershell
python sync_agent/agent.py --watch-dir ".\exports" --api-url "http://127.0.0.1:8000" --api-key "mnx_your_key" --once
```
