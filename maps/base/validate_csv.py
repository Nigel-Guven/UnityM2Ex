import csv
import re
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image


RELIGION_BLOCK_RE = re.compile(r"religions\s*\{([^}]*)\}", re.IGNORECASE)

# Special RGBs ignored in cross-checks and duplicate RGB checks:
# (0, 0, 0) = black (city location)
# (255, 255, 255) = white (port location)
# (41, 140, 233) = water
SPECIAL_RGBS: set[tuple[int, int, int]] = {
    (0, 0, 0),
    (255, 255, 255),
    (41, 140, 233),
    (41, 141, 237),
}

SPECIAL_RGB_STRINGS: set[str] = {
    f"{r} {g} {b}" for r, g, b in SPECIAL_RGBS
}


def parse_rgb_triplet(raw_rgb: str) -> tuple[int, int, int] | None:
    parts = raw_rgb.split()
    if len(parts) != 3:
        return None
    try:
        vals = tuple(int(p) for p in parts)
    except ValueError:
        return None
    if any(not (0 <= v <= 255) for v in vals):
        return None
    return (vals[0], vals[1], vals[2])


def validate_religions(religions_str: str) -> tuple[bool, str]:
    match = RELIGION_BLOCK_RE.search(religions_str)
    if not match:
        return False, "Missing or malformed `religions { ... }`"

    tokens = match.group(1).strip().split()
    if not tokens or len(tokens) % 2 != 0:
        return False, "Malformed token count inside `religions { ... }`"

    total = 0
    for i in range(1, len(tokens), 2):
        try:
            weight = int(tokens[i])
        except ValueError:
            return False, f"Non-integer religion weight '{tokens[i]}'"
        if weight < 0:
            return False, f"Negative religion weight '{weight}'"
        total += weight

    if total != 100:
        return False, f"Religion weights sum to {total} (expected 100)"

    return True, ""


def validate_regions_csv(csv_path: Path) -> tuple[list[dict], list[str]]:
    errors: list[str] = []
    rows_data: list[dict] = []

    required_cols = {
        "PROVINCE_NAME",
        "SETTLEMENT_NAME",
        "FACTION",
        "REBELS",
        "RGB",
        "MECHANICS",
        "TRIUMPH",
        "AGRI",
        "RELIGIONS",
    }

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return [], [f"{csv_path.name}: CSV has no header row."]

        missing = required_cols - {col.strip() for col in reader.fieldnames}
        if missing:
            return [], [f"{csv_path.name}: Missing columns: {sorted(missing)}"]

        for line_no, row in enumerate(reader, start=2):
            province = (row.get("PROVINCE_NAME") or "").strip()
            settlement = (row.get("SETTLEMENT_NAME") or "").strip()
            faction = (row.get("FACTION") or "").strip()
            rebels = (row.get("REBELS") or "").strip()
            raw_rgb = " ".join((row.get("RGB") or "").split())
            triumph = (row.get("TRIUMPH") or "").strip()
            agri = (row.get("AGRI") or "").strip()
            religions = (row.get("RELIGIONS") or "").strip()

            rgb_tuple = parse_rgb_triplet(raw_rgb)
            if not province:
                errors.append(f"{csv_path.name}:{line_no}: Empty PROVINCE_NAME")
            if not settlement:
                errors.append(f"{csv_path.name}:{line_no} ({province}): Empty SETTLEMENT_NAME")
            if not faction:
                errors.append(f"{csv_path.name}:{line_no} ({province}): Empty FACTION")
            if not rebels:
                errors.append(f"{csv_path.name}:{line_no} ({province}): Empty REBELS")

            if rgb_tuple is None:
                errors.append(f"{csv_path.name}:{line_no} ({province}): Invalid RGB '{raw_rgb}'")

            if not triumph.isdigit():
                errors.append(f"{csv_path.name}:{line_no} ({province}): Non-integer TRIUMPH '{triumph}'")

            if not agri.isdigit():
                errors.append(f"{csv_path.name}:{line_no} ({province}): Non-integer AGRI '{agri}'")

            ok_rel, rel_reason = validate_religions(religions)
            if not ok_rel:
                errors.append(f"{csv_path.name}:{line_no} ({province}): {rel_reason}")

            rows_data.append(
                {
                    "line": line_no,
                    "province": province,
                    "settlement": settlement,
                    "rgb": rgb_tuple,
                    "rgb_str": raw_rgb,
                }
            )

    for label, key in (
        ("PROVINCE_NAME", "province"),
        ("SETTLEMENT_NAME", "settlement"),
        ("RGB", "rgb_str"),
    ):
        counts = Counter(item[key] for item in rows_data if item[key])
        for val, cnt in counts.items():
            if key == "rgb_str" and val in SPECIAL_RGB_STRINGS:
                continue
            if cnt > 1:
                errors.append(f"{csv_path.name}: Duplicate {label} '{val}' ({cnt} rows)")

    return rows_data, errors


def cross_check_rgb(
    csv_path: Path,
    tga_path: Path,
    region_rows: list[dict],
    special_rgbs: set[tuple[int, int, int]] = SPECIAL_RGBS,
    max_reported: int = 30,
) -> list[str]:
    """Compare non-special RGBs in descr_regions.csv and map_features.tga in both directions."""
    errors: list[str] = []

    with Image.open(tga_path) as img:
        width, height = img.size
        arr = np.asarray(img.convert("RGB"), dtype=np.uint8)

    unique_colors, counts = np.unique(arr.reshape(-1, 3), axis=0, return_counts=True)
    map_rgb_counts: dict[tuple[int, int, int], int] = {
        (int(c[0]), int(c[1]), int(c[2])): int(cnt)
        for c, cnt in zip(unique_colors, counts)
    }

    csv_rgbs: set[tuple[int, int, int]] = set()
    for row in region_rows:
        rgb = row["rgb"]
        if rgb is None or rgb in special_rgbs:
            continue
        csv_rgbs.add(rgb)
        if rgb not in map_rgb_counts:
            errors.append(
                f"{csv_path.name}:{row['line']} ({row['province']}): "
                f"RGB {rgb[0]} {rgb[1]} {rgb[2]} not found in {tga_path.name}"
            )

    unknown_map_rgbs = [
        (rgb, cnt)
        for rgb, cnt in map_rgb_counts.items()
        if rgb not in special_rgbs and rgb not in csv_rgbs
    ]
    unknown_map_rgbs.sort(key=lambda item: item[1], reverse=True)

    for rgb, cnt in unknown_map_rgbs[:max_reported]:
        ys, xs = np.nonzero(
            (arr[:, :, 0] == rgb[0])
            & (arr[:, :, 1] == rgb[1])
            & (arr[:, :, 2] == rgb[2])
        )
        first_xy = (int(xs[0]), int(ys[0]))
        errors.append(
            f"{tga_path.name} ({width}x{height}): Unknown RGB {rgb[0]} {rgb[1]} {rgb[2]} "
            f"({cnt} px, first at {first_xy}) not in {csv_path.name}"
        )

    if len(unknown_map_rgbs) > max_reported:
        errors.append(
            f"{tga_path.name}: ...and {len(unknown_map_rgbs) - max_reported} more unknown colors."
        )

    return errors


def main() -> None:
    csv_path = Path("descr_regions.csv")
    tga_path = Path("map_regions.tga")

    issues: list[str] = []
    region_rows: list[dict] = []

    if not csv_path.exists():
        issues.append(f"Missing required file: {csv_path}")
    else:
        region_rows, csv_errors = validate_regions_csv(csv_path)
        issues.extend(csv_errors)

    if not tga_path.exists():
        issues.append(f"Missing required file: {tga_path}")
    elif region_rows:
        issues.extend(cross_check_rgb(csv_path, tga_path, region_rows))

    if not issues:
        print(f"OK: Validated {len(region_rows)} CSV regions against {tga_path.name} with 0 issues.")
    else:
        print(f"Found {len(issues)} issue(s):")
        for err in issues:
            print(f"  - {err}")


if __name__ == "__main__":
    main()