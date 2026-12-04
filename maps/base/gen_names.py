import csv
from pathlib import Path


def generate_region_name_files(
    csv_path: Path,
    lookup_path: Path,
    campaign_names_path: Path,
    *,
    display_name_overrides: dict[str, str] | None = None,
    line_ending: str = "\r\n",
) -> int:
    overrides = display_name_overrides or {}
    lookup_lines: list[str] = []
    campaign_lines: list[str] = []
    count = 0

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            province_id = row["PROVINCE_NAME"].strip()
            short_id = row["SETTLEMENT_NAME"].strip()
            if not province_id or not short_id:
                continue

            display_name = overrides.get(province_id) or overrides.get(short_id) or short_id

            lookup_lines.append(short_id)
            lookup_lines.append(province_id)

            campaign_lines.append(f"{{{province_id}}}{display_name}")
            campaign_lines.append(f"{{{short_id}}}{short_id}")
            count += 1

    lookup_path.write_text(
        line_ending.join(lookup_lines) + (line_ending if lookup_lines else ""),
        encoding="utf-8",
        newline="",
    )
    campaign_names_path.write_text(
        line_ending.join(campaign_lines) + (line_ending if campaign_lines else ""),
        encoding="utf-8",
        newline="",
    )
    return count


if __name__ == "__main__":
    input_csv = Path("descr_regions.csv")
    lookup_out = Path("descr_regions_and_settlement_name_lookup.txt")
    campaign_out = Path("imperial_campaign_regions_and_settlement_names.txt")

    # Optional: map a PROVINCE_NAME or SETTLEMENT_NAME to a custom localized display name
    custom_names = {
        # "Tenochtitlan_Province": "Mexico",
        # "Roman_Province": "Latium",
    }

    written = generate_region_name_files(
        input_csv,
        lookup_out,
        campaign_out,
        display_name_overrides=custom_names,
    )
    print(f"Processed {written} regions into {lookup_out} and {campaign_out}")