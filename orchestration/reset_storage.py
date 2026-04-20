"""Safely remove generated storage files before rerunning the pipeline."""

import argparse
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

STORAGE_ROOT = PROJECT_ROOT / "storage"
DEFAULT_TARGETS = ("bronze", "silver", "gold")


def collect_generated_files(targets: list[str]) -> list[Path]:
    files: list[Path] = []

    for target in targets:
        target_root = STORAGE_ROOT / target
        if not target_root.exists():
            logging.info("Skipping missing storage target: %s", target_root)
            continue

        for path in target_root.rglob("*"):
            if path.is_file() and path.name != ".gitkeep":
                files.append(path)

    return sorted(files)


def cleanup_empty_directories(targets: list[str]) -> None:
    for target in targets:
        target_root = STORAGE_ROOT / target
        if not target_root.exists():
            continue

        for directory in sorted((path for path in target_root.rglob("*") if path.is_dir()), reverse=True):
            if any(directory.iterdir()):
                continue
            directory.rmdir()
            logging.info("Removed empty directory %s", directory.relative_to(PROJECT_ROOT))


def reset_storage(targets: list[str], dry_run: bool = True) -> None:
    files = collect_generated_files(targets)

    if not files:
        logging.info("No generated storage files found for targets: %s", ", ".join(targets))
        return

    action = "Would remove" if dry_run else "Removing"
    logging.info("%s %s generated storage files", action, len(files))

    for path in files:
        relative_path = path.relative_to(PROJECT_ROOT)
        if dry_run:
            logging.info("Would remove %s", relative_path)
        else:
            path.unlink()
            logging.info("Removed %s", relative_path)

    if not dry_run:
        cleanup_empty_directories(targets)
        logging.info("Storage reset completed for targets: %s", ", ".join(targets))
    else:
        logging.info("Dry run complete. Re-run with --confirm to actually delete files.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Remove generated storage files while preserving folder scaffolding.")
    parser.add_argument(
        "--targets",
        nargs="+",
        choices=["bronze", "silver", "gold"],
        default=list(DEFAULT_TARGETS),
        help="Storage layers to clean. Defaults to bronze silver gold.",
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Actually delete files. Without this flag, the script only shows what would be removed.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    try:
        args = parse_args()
        reset_storage(targets=args.targets, dry_run=not args.confirm)
    except Exception as exc:
        logging.exception("Storage reset failed: %s", exc)
        raise
