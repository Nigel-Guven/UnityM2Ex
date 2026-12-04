import csv
import re
from pathlib import Path


def parse_religion_total(religions_str: str) -> int:
    """Sum numeric religion weights inside `religions { ... }`."""
    match = re.search(r"\{([^}]*)\}", religions_str)
    content = match.group(1) if match else religions_str
    return sum(int(val) for val in re.findall(r"-?\d+", content))


def normalize_mechanics(mechanics_str: str) -> str:
    """Normalize comma-separated mechanics to `a, b, c` format."""
    parts = [item.strip() for item in mechanics_str.split(",") if item.strip()]
    if not parts:
        return "none"
    return ", ".join(parts)


def format_region_block(row: dict[str, str], line_ending: str = "\r\n") -> str:
    """Format a single CSV row into a tab-indented `descr_regions` block."""
    province = row["PROVINCE_NAME"].strip()
    settlement = row["SETTLEMENT_NAME"].strip()
    faction = row["FACTION"].strip()
    rebels = row["REBELS"].strip()
    rgb = row["RGB"].strip()
    mechanics = normalize_mechanics(row["MECHANICS"])
    triumph = row["TRIUMPH"].strip()
    agri = row["AGRI"].strip()
    religions = row["RELIGIONS"].strip()

    religion_total = parse_religion_total(religions)
    if religion_total != 100:
        raise ValueError(
            f"{province}: RELIGIONS sum to {religion_total}, expected 100."
        )

    lines = [
        province,
        f"\t{settlement}",
        f"\t{faction}",
        f"\t{rebels}",
        f"\t{rgb}",
        f"\t{mechanics}",
        f"\t{triumph}",
        f"\t{agri}",
        f"\t{religions}",
    ]
    return line_ending.join(lines) + line_ending


def generate_descr_regions(
    csv_path: Path,
    output_path: Path,
    *,
    strict_religions: bool = True,
    line_ending: str = "\r\n",
) -> int:
    blocks: list[str] = []

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader, start=2):
            try:
                blocks.append(format_region_block(row, line_ending=line_ending))
            except ValueError as exc:
                if strict_religions:
                    raise ValueError(f"Line {idx} - {exc}") from exc
                print(f"Warning (Line {idx}): {exc}")
                province = row["PROVINCE_NAME"].strip()
                mechanics = normalize_mechanics(row["MECHANICS"])
                lines = [
                    province,
                    f"\t{row['SETTLEMENT_NAME'].strip()}",
                    f"\t{row['FACTION'].strip()}",
                    f"\t{row['REBELS'].strip()}",
                    f"\t{row['RGB'].strip()}",
                    f"\t{mechanics}",
                    f"\t{row['TRIUMPH'].strip()}",
                    f"\t{row['AGRI'].strip()}",
                    f"\t{row['RELIGIONS'].strip()}",
                ]
                blocks.append(line_ending.join(lines) + line_ending)

    output_path.write_text("".join(blocks), encoding="utf-8", newline="")
    return len(blocks)


if __name__ == "__main__":
    input_csv = Path("descr_regions.csv")
    output_txt = Path("descr_regions_temp.txt")

    count = generate_descr_regions(input_csv, output_txt)
    print(f"Wrote {count} regions to {output_txt}")