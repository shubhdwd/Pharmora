"""Pharmora Desktop Sync Agent (Windows / Cross-Platform Folder Watcher).

Watches a local pharmacy billing-software export folder (e.g., Marg ERP, RetailGraph,
SmartChemist CSV/Excel exports) and securely uploads new or updated `.csv`/`.xlsx`
files to the Pharmora backend (`POST /api/v1/ingest/csv`) using a pharmacy-specific
`X-API-Key` connector token with SHA-256 deduplication and exponential backoff retry.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import time
from typing import Iterable

import httpx

SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xlsm"}


def configure_logging(log_path: Path) -> logging.Logger:
    logger = logging.getLogger("pharmora.sync_agent")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    fh = RotatingFileHandler(log_path, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)
    return logger


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_state(state_file: Path) -> dict[str, str]:
    if not state_file.exists():
        return {}
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_state(state_file: Path, state: dict[str, str]) -> None:
    state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")


def upload_export_file(
    file_path: Path,
    *,
    api_url: str,
    api_key: str,
    max_retries: int = 3,
    timeout_sec: float = 30.0,
    logger: logging.Logger | None = None,
) -> dict:
    endpoint = f"{api_url.rstrip('/')}/api/v1/ingest/csv"
    content = file_path.read_bytes()
    mime = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if file_path.suffix.lower() in {".xlsx", ".xlsm"}
        else "text/csv"
    )
    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            with httpx.Client(timeout=timeout_sec) as client:
                resp = client.post(
                    endpoint,
                    headers={"X-API-Key": api_key},
                    files={"file": (file_path.name, content, mime)},
                )
            if resp.status_code < 500:
                resp.raise_for_status()
                return resp.json()
            raise httpx.HTTPStatusError(
                f"Server returned {resp.status_code}", request=resp.request, response=resp
            )
        except Exception as exc:
            last_exc = exc
            if attempt < max_retries:
                delay = 2 ** (attempt - 1)
                if logger:
                    logger.warning(
                        "Upload attempt %d/%d failed for %s (%s); retrying in %ds",
                        attempt,
                        max_retries,
                        file_path.name,
                        exc,
                        delay,
                    )
                time.sleep(delay)
    assert last_exc is not None
    raise last_exc


def scan_and_sync(
    watch_dir: Path,
    *,
    api_url: str,
    api_key: str,
    state_file: Path,
    logger: logging.Logger,
) -> dict[str, int]:
    watch_dir.mkdir(parents=True, exist_ok=True)
    state = load_state(state_file)
    uploaded = 0
    skipped = 0
    failed = 0

    files: Iterable[Path] = sorted(
        p for p in watch_dir.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    for fp in files:
        digest = sha256_file(fp)
        if state.get(fp.name) == digest:
            skipped += 1
            continue
        try:
            res = upload_export_file(fp, api_url=api_url, api_key=api_key, logger=logger)
            state[fp.name] = digest
            save_state(state_file, state)
            uploaded += 1
            logger.info(
                "Synced %s -> status=%s accepted=%s review=%s",
                fp.name,
                res.get("status"),
                res.get("accepted_rows"),
                res.get("review_rows"),
            )
        except Exception as exc:
            failed += 1
            logger.error("Failed to sync %s: %s", fp.name, exc)

    return {"uploaded": uploaded, "skipped": skipped, "failed": failed}


def watch_loop(
    watch_dir: Path,
    *,
    api_url: str,
    api_key: str,
    interval_sec: float = 15.0,
    once: bool = False,
) -> None:
    logger = configure_logging(watch_dir / ".pharmora_sync.log")
    state_file = watch_dir / ".pharmora_sync_state.json"

    logger.info("Pharmora Sync Agent started (watching=%s, api=%s)", watch_dir, api_url)
    scan_and_sync(watch_dir, api_url=api_url, api_key=api_key, state_file=state_file, logger=logger)
    if once:
        return

    try:
        from watchdog.events import FileSystemEventHandler
        from watchdog.observers import Observer

        class _Handler(FileSystemEventHandler):
            def on_created(self, event):  # pragma: no cover - OS FS callback
                if not event.is_directory:
                    scan_and_sync(
                        watch_dir, api_url=api_url, api_key=api_key, state_file=state_file, logger=logger
                    )

            def on_modified(self, event):  # pragma: no cover - OS FS callback
                if not event.is_directory:
                    scan_and_sync(
                        watch_dir, api_url=api_url, api_key=api_key, state_file=state_file, logger=logger
                    )

        observer = Observer()
        observer.schedule(_Handler(), str(watch_dir), recursive=False)
        observer.start()
        try:
            while True:
                time.sleep(interval_sec)
                scan_and_sync(
                    watch_dir, api_url=api_url, api_key=api_key, state_file=state_file, logger=logger
                )
        finally:
            observer.stop()
            observer.join()
    except ImportError:
        logger.info("watchdog not installed; using %ss polling loop.", interval_sec)
        while True:
            time.sleep(interval_sec)
            scan_and_sync(
                watch_dir, api_url=api_url, api_key=api_key, state_file=state_file, logger=logger
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Pharmora Windows Billing Export Sync Agent")
    parser.add_argument(
        "--watch-dir",
        default=os.environ.get("PHARMORA_WATCH_DIR", r"D:\Marg\Export\Stock"),
        help="Folder where billing software exports CSV/Excel files",
    )
    parser.add_argument(
        "--api-url",
        default=os.environ.get("PHARMORA_API_URL", "http://127.0.0.1:8000"),
        help="Pharmora backend base URL",
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("PHARMORA_API_KEY", ""),
        help="Pharmacy connector X-API-Key (mnx_...)",
    )
    parser.add_argument("--interval", type=float, default=15.0, help="Fallback poll interval in seconds")
    parser.add_argument("--once", action="store_true", help="Run a single scan and exit")
    args = parser.parse_args()

    if not args.api_key:
        raise SystemExit("Error: --api-key or PHARMORA_API_KEY is required.")

    watch_loop(
        Path(args.watch_dir),
        api_url=args.api_url,
        api_key=args.api_key,
        interval_sec=args.interval,
        once=args.once,
    )


if __name__ == "__main__":
    main()
