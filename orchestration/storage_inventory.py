"""Inspect files under storage/ before resetting or rerunning the pipeline."""

import argparse
import logging
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

STORAGE_ROOT = PROJECT_ROOT / "storage"


def format_size(num_bytes: int) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    size = float(num_bytes)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{num_bytes} B"


def build_inventory(include_gitkeep: bool = False) -> list[Path]:
    if not STORAGE_ROOT.exists():
        raise FileNotFoundError(f"Storage root does not exist: {STORAGE_ROOT}")

    files = [path for path in STORAGE_ROOT.rglob("*") if path.is_file()]
    if not include_gitkeep:
        files = [path for path in files if path.name != ".gitkeep"]
    return sorted(files)


def print_summary(files: list[Path]) -> None:
    summary: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "bytes": 0})

    for path in files:
        relative_parts = path.relative_to(STORAGE_ROOT).parts
        layer = "/".join(relative_parts[:2]) if len(relative_parts) >= 2 else relative_parts[0]
        summary[layer]["files"] += 1
        summary[layer]["bytes"] += path.stat().st_size

    logging.info("Storage inventory summary")
    for layer in sorted(summary):
        logging.info(
            "%s -> %s files, %s",
            layer,
            summary[layer]["files"],
            format_size(summary[layer]["bytes"]),
        )


def format_modified_time(path: Path) -> str:
    modified_at = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    return modified_at.isoformat()


def run_inventory(include_gitkeep: bool = False, summary_only: bool = False) -> None:
    files = build_inventory(include_gitkeep=include_gitkeep)
    if not files:
        logging.info("No storage files found under %s", STORAGE_ROOT)
        return

    print_summary(files)
    if not summary_only:
        for path in files:
            stat = path.stat()
            relative_path = path.relative_to(PROJECT_ROOT)
            logging.info(
                "%s | %s | modified=%s",
                relative_path,
                format_size(stat.st_size),
                format_modified_time(path),
            )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="List storage files before resetting or rerunning the pipeline.")
    parser.add_argument(
        "--include-gitkeep",
        action="store_true",
        help="Include .gitkeep files in the listing.",
    )
    parser.add_argument(
        "--summary-only",
        action="store_true",
        help="Only print the per-layer summary.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    try:
        args = parse_args()
        run_inventory(include_gitkeep=args.include_gitkeep, summary_only=args.summary_only)
    except Exception as exc:
        logging.exception("Storage inventory failed: %s", exc)
        raise
