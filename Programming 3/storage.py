import json
import os


def load_records(records_file):
    """Load saved records, recover from a damaged JSON file, and migrate old keys."""
    if not os.path.exists(records_file):
        with open(records_file, "w") as rf:
            json.dump([], rf)
        records = []
    else:
        try:
            with open(records_file, "r") as rf:
                records = json.load(rf)
            if not isinstance(records, list):
                raise ValueError("Expected a list of tickets.")
            for record in records:
                if not isinstance(record, dict):
                    raise ValueError("Expected a ticket record.")
        except ValueError:
            backup_file = os.path.join(
                os.path.dirname(records_file), "records_backup.json"
            )
            backup_number = 1
            while os.path.exists(backup_file):
                backup_file = os.path.join(
                    os.path.dirname(records_file), f"records_backup_{backup_number}.json"
                )
                backup_number += 1
            os.replace(records_file, backup_file)
            print("[!] records.json was damaged/corrupted. "
                  f"Saved a copy as {os.path.basename(backup_file)}")
            records = []
            with open(records_file, "w") as rf:
                json.dump([], rf)

    # Rename the old key and save once if any records were changed.
    # This changes household_number to lot_number.
    records_changed = False
    for record in records:
        if "household_number" in record:
            if "lot_number" not in record:
                record["lot_number"] = record["household_number"]
            del record["household_number"]
            records_changed = True

    if records_changed:
        save_records(records, records_file)

    return records


def save_records(records, records_file):
    """Write all records back to the JSON file."""
    with open(records_file, "w") as rf:
        json.dump(records, rf, indent=2)
