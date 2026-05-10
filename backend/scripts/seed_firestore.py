"""
Seed Firestore with events from a local JSON file.

Usage:
  python -m scripts.seed_firestore                          # default file, dry-run off
  python -m scripts.seed_firestore --dry-run               # validate only, no writes
  python -m scripts.seed_firestore --file path/to/file.json
  python -m scripts.seed_firestore --collection my-events  # override collection name
  python -m scripts.seed_firestore --reset                 # mark all as pending before seeding

Requirements: GOOGLE_CLOUD_PROJECT env var (or backend/.env), plus valid ADC credentials.
"""

import argparse
import json
import sys
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

# ── Allow running from repo root: python -m scripts.seed_firestore ──────────
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DEFAULT_JSON = Path(__file__).resolve().parents[2] / "gemini-code-1778392800323.json"
BATCH_SIZE = 400  # Firestore batch write limit is 500; use 400 for safety


class TrapDocument(BaseModel):
    id: str
    label: str
    content: str
    year: int
    category: str
    accent_color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    weight: Literal["normal", "bold"]
    speed_modifier: float = Field(gt=0)
    priority: int = Field(ge=1)
    timestamp: int
    status: Literal["pending", "consumed"] = "pending"


def load_and_validate(file_path: Path) -> tuple[list[TrapDocument], list[tuple[int, str, str]]]:
    """Returns (valid_docs, errors). errors = list of (index, id_or_NA, message)."""
    with open(file_path, encoding="utf-8") as f:
        raw = json.load(f)

    if not isinstance(raw, list):
        print("ERROR: JSON root must be an array.", file=sys.stderr)
        sys.exit(1)

    valid: list[TrapDocument] = []
    errors: list[tuple[int, str, str]] = []

    for i, item in enumerate(raw):
        item_id = item.get("id", "N/A") if isinstance(item, dict) else "N/A"
        try:
            valid.append(TrapDocument(**item))
        except ValidationError as exc:
            errors.append((i, item_id, str(exc)))

    return valid, errors


def seed(
    docs: list[TrapDocument],
    collection_name: str,
    project_id: str,
    dry_run: bool,
    reset: bool,
) -> None:
    from google.cloud import firestore  # imported late so --dry-run works without google-cloud

    db = firestore.Client(project=project_id)
    col = db.collection(collection_name)

    if reset:
        print(f"[reset] Marking all existing documents as 'pending' in '{collection_name}'...")
        if not dry_run:
            existing = col.stream()
            reset_batch = db.batch()
            count = 0
            for doc in existing:
                reset_batch.update(doc.reference, {"status": "pending"})
                count += 1
                if count % BATCH_SIZE == 0:
                    reset_batch.commit()
                    reset_batch = db.batch()
            if count % BATCH_SIZE != 0:
                reset_batch.commit()
            print(f"[reset] {count} documents reset.")
        else:
            print("[reset] Skipped (dry-run).")

    total = len(docs)
    written = 0
    skipped = 0

    for batch_start in range(0, total, BATCH_SIZE):
        chunk = docs[batch_start : batch_start + BATCH_SIZE]
        batch = db.batch() if not dry_run else None

        for doc in chunk:
            ref = col.document(doc.id)
            payload = doc.model_dump(exclude={"id"})

            if dry_run:
                print(f"  [dry-run] Would write: {doc.id!r} — {doc.label!r} ({doc.category}, {doc.year})")
                written += 1
                continue

            # Use set() with merge=False: idempotent full overwrite keyed by the JSON's own UUID.
            batch.set(ref, payload)
            written += 1

        if not dry_run and batch is not None:
            batch.commit()
            print(f"  Committed batch [{batch_start + 1}–{batch_start + len(chunk)}] of {total}")

    print(f"\nDone. {written} written, {skipped} skipped.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Firestore with events from a JSON file.")
    parser.add_argument("--file", type=Path, default=DEFAULT_JSON, help="Path to the JSON source file")
    parser.add_argument("--collection", type=str, default=None, help="Firestore collection name (default: from settings)")
    parser.add_argument("--project", type=str, default=None, help="Google Cloud project ID (default: from settings)")
    parser.add_argument("--dry-run", action="store_true", help="Validate and print what would be written, without touching Firestore")
    parser.add_argument("--reset", action="store_true", help="Before seeding, mark all existing docs as 'pending'")
    args = parser.parse_args()

    # Resolve project and collection from settings if not given on CLI.
    # Import settings late so the script can still --dry-run without a .env.
    project_id = args.project
    collection_name = args.collection
    if project_id is None or collection_name is None:
        try:
            from core.config import settings
            project_id = project_id or settings.GOOGLE_CLOUD_PROJECT
            collection_name = collection_name or settings.FIRESTORE_COLLECTION
        except Exception as exc:
            print(f"ERROR: Could not load settings ({exc}).\nPass --project and --collection explicitly, or create backend/.env.", file=sys.stderr)
            sys.exit(1)

    if not args.file.exists():
        print(f"ERROR: File not found: {args.file}", file=sys.stderr)
        sys.exit(1)

    print(f"Loading: {args.file}")
    docs, errors = load_and_validate(args.file)

    if errors:
        print(f"\n{len(errors)} validation error(s):")
        for idx, doc_id, msg in errors:
            print(f"  [#{idx} id={doc_id!r}] {msg}")
        print()

    print(f"Valid documents: {len(docs)}")
    if not docs:
        print("Nothing to seed.")
        sys.exit(0)

    mode = "DRY-RUN" if args.dry_run else "LIVE"
    print(f"\nTarget: project={project_id!r}, collection={collection_name!r}, mode={mode}\n")

    seed(docs, collection_name, project_id, dry_run=args.dry_run, reset=args.reset)


if __name__ == "__main__":
    main()
