"""Download only the columns required for the fixed historical cohort."""

import csv
import hashlib
import io
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SOURCE = "https://data.cityofchicago.org/resource/4ijn-s7e5.csv"
METADATA = "https://data.cityofchicago.org/api/views/4ijn-s7e5"
FIELDS = ("inspection_id", "license_", "inspection_date", "inspection_type", "results", "risk", "zip", "violations")
PAGE_SIZE = 12_000


def fetch(url: str) -> bytes:
    """Retry transient publisher and connection failures."""
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers={"User-Agent": "InspectionPriorityResearch/1.0"}), timeout=90) as response:
                return response.read()
        except (HTTPError, URLError, TimeoutError) as exc:
            if attempt == 3 or (isinstance(exc, HTTPError) and exc.code not in {429, 500, 502, 503, 504}):
                raise
            time.sleep(2**attempt)
    raise RuntimeError("Unreachable retry state")


def download(raw_dir: Path) -> Path:
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_file = raw_dir / "food_inspections.csv"
    manifest = raw_dir / "manifest.json"
    if raw_file.exists() and manifest.exists():
        verify_snapshot(raw_file, manifest)
        return raw_file
    retrieved_at = datetime.now(UTC).isoformat(timespec="seconds")
    metadata = json.loads(fetch(METADATA))
    temporary = raw_dir / "food_inspections.csv.part"
    cursor = 0
    row_count = 0
    with temporary.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(FIELDS)
        while True:
            query = {
                "$select": ",".join(FIELDS),
                "$where": "inspection_date >= '2018-07-01T00:00:00' AND inspection_date < '2025-12-29T00:00:00' "
                f"AND inspection_id > {cursor}",
                "$order": "inspection_id ASC",
                "$limit": PAGE_SIZE,
            }
            body = fetch(f"{SOURCE}?{urlencode(query)}").decode("utf-8-sig")
            reader = csv.reader(io.StringIO(body, newline=""))
            if tuple(next(reader, [])) != FIELDS:
                raise ValueError("Unexpected source columns")
            page_count = 0
            for row in reader:
                if len(row) != len(FIELDS) or int(row[0]) <= cursor:
                    raise ValueError("Unexpected source page shape or inspection ID order")
                cursor = int(row[0])
                writer.writerow(row)
                page_count += 1
            row_count += page_count
            if page_count < PAGE_SIZE:
                break
    if row_count < 100_000:
        raise ValueError(f"Truncated source snapshot: {row_count:,} rows")
    if metadata.get("rowsUpdatedAt") != json.loads(fetch(METADATA)).get("rowsUpdatedAt"):
        raise RuntimeError("City data changed during acquisition. Retry the snapshot.")
    provenance = {
        "source": SOURCE,
        "retrieved_at_utc": retrieved_at,
        "publisher_rows_updated_at_unix": metadata.get("rowsUpdatedAt"),
        "publisher_license_id": metadata.get("licenseId"),
        "historical_start_inclusive": "2018-07-01",
        "historical_end_exclusive": "2025-12-29",
        "rows": row_count,
        "sha256": hashlib.sha256(temporary.read_bytes()).hexdigest(),
    }
    temporary.replace(raw_file)
    manifest_tmp = manifest.with_suffix(".json.part")
    manifest_tmp.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    manifest_tmp.replace(manifest)
    return raw_file


def verify_snapshot(raw_file: Path, manifest: Path) -> dict:
    provenance = json.loads(manifest.read_text(encoding="utf-8"))
    if hashlib.sha256(raw_file.read_bytes()).hexdigest() != provenance["sha256"]:
        raise ValueError("Raw snapshot does not match its manifest. Restore the original file or use a new work directory.")
    return provenance
