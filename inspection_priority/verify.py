"""Compare a regenerated public export with the frozen release."""

import argparse
import json
import math
from pathlib import Path


def differences(left, right, key: str = "$") -> list[str]:
    if isinstance(left, dict) and isinstance(right, dict) and left.keys() == right.keys():
        return [
            error
            for name in left
            if name not in {"retrieved_at_utc", "publisher_rows_updated_at_unix"}
            for error in differences(left[name], right[name], f"{key}.{name}")
        ]
    if isinstance(left, list) and isinstance(right, list) and len(left) == len(right):
        return [error for index, (a, b) in enumerate(zip(left, right)) for error in differences(a, b, f"{key}[{index}]")]
    if isinstance(left, float) and isinstance(right, float) and math.isclose(left, right, abs_tol=1e-7, rel_tol=1e-6):
        return []
    return [] if left == right else [key]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("regenerated", type=Path)
    args = parser.parse_args()
    release, regenerated = [json.loads(path.read_text(encoding="utf-8")) for path in (args.release, args.regenerated)]
    mismatches = differences(release, regenerated)
    if mismatches:
        raise SystemExit(f"{len(mismatches)} mismatches: {', '.join(mismatches[:10])}. Check source digest and environment.")
    print("Regeneration matches the release, including raw source digest.")


if __name__ == "__main__":
    main()
