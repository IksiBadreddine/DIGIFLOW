"""Run the persistent ingestion worker independently from FastAPI.

Examples::

    uv run python -m app.ingestion_worker --once
    uv run python -m app.ingestion_worker --worker-id macstudio-1
"""

from __future__ import annotations

import argparse
import logging
import signal
from threading import Event

from app.core.database import get_session_factory
from app.modules.ingestion.worker import IngestionWorker
from config import get_settings


def main() -> int:
    parser = argparse.ArgumentParser(description="DIGIFLOW persistent document ingestion worker")
    parser.add_argument("--once", action="store_true", help="process at most one available job")
    parser.add_argument("--worker-id", default=None)
    args = parser.parse_args()
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)
    worker = IngestionWorker(get_session_factory(), worker_id=args.worker_id)
    if args.once:
        worker.run_once()
        return 0
    stop_event = Event()
    signal.signal(signal.SIGTERM, lambda *_: stop_event.set())
    signal.signal(signal.SIGINT, lambda *_: stop_event.set())
    worker.run_forever(stop_event)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
