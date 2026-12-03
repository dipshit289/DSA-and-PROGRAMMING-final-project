import getpass
import json
import os
from copy import deepcopy # For qol, basically tells the program to remember what the fountain records looked like before an edit to avoid overwriting
from datetime import date
from student_dashboard import (
    due_date, due_status, due_soon_days, latest_test, show_header, show_section,
    test_date, view_dashboard,
)
from water_quality import evaluate_water_quality, reading_pair, number_of_readings, record_number


project_folder = os.path.dirname(os.path.abspath(__file__))


# Check the entered username and password against the personnel accounts.
def personnel_login(users):
    show_header("Personnel Login")
    username = input("Username: ").strip()
    password = getpass.getpass("Password: ", echo_char="*")
    if not username or not password:
        return False
    for account in users:
        if not isinstance(account, dict):
            continue
        if account.get("username") == username and account.get("password") == password:
            return True
    return False


# Find the first fountain with a matching ID or a location containing the keyword.
def linear_search_fountain(records, keyword):
    keyword = keyword.strip().lower()
    if keyword == "":
        return None
    for fountain in records:
        if keyword == fountain["id"].lower() or keyword in fountain["location"].lower():
            return fountain
    return None


# Require a positive whole-number retention limit when one is configured.
def validate_limit(limit):
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError("The archive limit must be a positive whole number.")


# Keep the newest tests active and move older complete records to the archive.
def archive_tests(fountain, limit):
    validate_limit(limit)
    history = fountain.setdefault("test_history", [])
    history.sort(key=test_date)
    if limit is None:
        return
    archive = fountain.setdefault("archived_tests", [])
    while len(history) > limit:
        archive.append(history.pop(0))
    archive.sort(key=test_date)


# Display archived dates and readings, flagging incomplete historical records.
def show_archive(fountain):
    show_header("Archived Water Tests")
    archive = fountain.get("archived_tests", [])
    if not archive:
        print("No archived water tests.")
    for test in sorted(archive, key=test_date, reverse=True):
        print("Historical readings - not the current water status:", test["date"])
        readings = test.get("readings")
        if evaluate_water_quality(test) is None:
            print("Incomplete or invalid readings. Check the archived record.")
        if isinstance(readings, list):
            for reading in readings:
                if isinstance(reading, dict):
                    print("pH:", reading.get("ph", "Missing"),
                          "| Cloudiness:", reading.get("turbidity", "Missing"), "NTU")


# Read an ISO date, defaulting a blank water-test date to today.
def ask_date(prompt, today, water_test=False):
    while True:
        text = input(prompt).strip()
        if text == "" and water_test:
            return today.isoformat()
        try:
            entered = date.fromisoformat(text)
            if entered.isoformat() == text and (water_test or entered <= today):
                return text
        except ValueError:
            pass
        print("Enter a valid YYYY-MM-DD date. Completed maintenance cannot be in the future.")


# Read a positive maintenance interval that produces a valid due date.
def ask_cycle(start, unit):
    if due_date(start, 1, unit) is None:
        raise ValueError("No valid cycle is possible for this start date and unit.")
    while True:
        try:
            cycle = int(input("Cycle in " + unit + ": "))
            if due_date(start, cycle, unit) is not None:
                return cycle
        except ValueError:
            pass
        print("Enter a positive whole number with a valid due date.")


# Prompt for a filter condition and return its stored label.
def ask_condition():
    conditions = {"1": "NORMAL", "2": "NEEDS INSPECTION", "3": "REPLACEMENT REQUIRED"}
    while True:
        choice = input("1 Normal | 2 Needs inspection | 3 Replacement required: ").strip()
        if choice in conditions:
            return conditions[choice]
        print("Choose 1, 2, or 3.")


# Record a maintenance change in memory and return whether it needs saving.
def update_maintenance(fountain, today):
    show_header("Update Maintenance")
    task = input("1 Record cleaning | 2 Replace filter | 3 Record condition: ").strip()
    if task == "1":
        start = ask_date("Cleaning date: ", today)
        cycle = ask_cycle(start, "days")
        fountain["last_cleaned"] = start
        fountain["cleaning_cycle_days"] = cycle
    elif task == "2":
        start = ask_date("Replacement date: ", today)
        cycle = ask_cycle(start, "months")
        condition = ask_condition()
        fountain["filter_replaced"] = start
        fountain["filter_cycle_months"] = cycle
        fountain["filter_condition"] = condition
    elif task == "3":
        fountain["filter_condition"] = ask_condition()
    else:
        print("Invalid choice.")
        return False
    return True


# Collect five valid pairs, log their assessment, and apply the retention limit.
def encode_water_test(fountain, today, limit):
    validate_limit(limit)
    show_header("Encode Water Test")
    day = ask_date("Test date (blank = Today): ", today, water_test=True)
    readings = []
    for number in range(1, number_of_readings + 1):
        while True:
            text = input(f"Reading {number} - pH, turbidity: ")
            parts = text.split(",")
            if len(parts) == 2:
                pair = reading_pair(parts[0], parts[1])
                if pair is not None:
                    ph, turbidity = pair
                    readings.append({"ph": record_number(ph), "turbidity": record_number(turbidity)})
                    break
            print("Invalid reading. Enter it again.")

    test = {"date": day, "readings": readings}
    test["alert"] = evaluate_water_quality(test)["status"]
    fountain.setdefault("test_history", []).append(test)
    archive_tests(fountain, limit)


# Load the files, choose a role, then repeat the menu until Exit.
def main(today=None):
    if today is None:
        today = date.today()
    try:
        if not os.path.exists(os.path.join(project_folder, "water_records.json")):
            save_records([], create_only=True)
        read_records()
        users = load_optional("users.json", [])
        if not isinstance(users, list):
            raise ValueError("Expected a list of personnel accounts.")
        if not users:
            print("No personnel accounts found. Personnel features unavailable.")
        settings = load_optional("settings.json", {})
        if not isinstance(settings, dict):
            raise ValueError("Expected a settings dictionary.")
        limit = settings.get("max_active_test_records")
        validate_limit(limit)
    except (ValueError, OSError) as error:
        print("Cannot start:", error)
        return

    try:
        run_menu(users, today, limit)
    except (EOFError, KeyboardInterrupt):
        print("\nClosing the fountain monitor.")


def run_menu(users, today, limit):
    show_header("School Drinking Fountain Monitor")
    show_section("Select Your Role")
    print("1. Student")
    print("2. Personnel")
    is_personnel = False
    if input("Choice: ").strip() == "2" and users:
        is_personnel = personnel_login(users)
        if not is_personnel:
            print("Login failed. Opening student view.")

    while True:
        if is_personnel:
            show_header("Personnel Menu")
            print("1. Encode new water test")
            print("2. Update maintenance records")
        else:
            show_header("Student Menu")
        print("3. View Student Dashboard")
        print("4. View Archived Tests")
        print("5. Exit")
        print("-" * 40)
        choice = input("Choice: ").strip()
        if choice == "5":
            print("-" * 40)
            print("Thank you for using the Water Safety Monitoring System.")
            return

        allowed = ["3", "4"]
        if is_personnel:
            allowed.extend(["1", "2"])
        if choice not in allowed:
            print("Invalid choice. Please try again.")
            continue

        keyword = input("Fountain ID or location: ")
        try:
            records = read_records()  # Pick up edits saved since the last menu choice.
        except (ValueError, OSError) as error:
            print("Cannot read fountain records:", error)
            continue
        fountain = linear_search_fountain(records, keyword)
        if fountain is None:
            print("Fountain not found.")
            continue
        if choice == "3":
            view_dashboard(fountain, today)
            continue
        if choice == "4":
            show_archive(fountain)
            continue

        # Keep a separate copy from before the edit so save_records can detect conflicts.
        previous = deepcopy(records)
        try:
            if choice == "1":
                encode_water_test(fountain, today, limit)
                save_records(records, previous)
                view_dashboard(fountain, today)
            elif choice == "2":
                if update_maintenance(fountain, today):
                    save_records(records, previous)
                    print("Maintenance record saved.")
        except (ValueError, OSError) as error:
            print("Change could not be saved:", error)


# File handling: the menu above only needs load_optional, read_records and save_records.

# Report nonstandard JSON numbers before they enter the records in memory.
def reject_json_constant(value):
    raise ValueError(f"Invalid JSON number: {value}")


# Read a project data file, preserving the precision of stored measurements.
def load_json(filename):
    path = os.path.join(project_folder, filename)
    with open(path, encoding="utf-8") as file:
        if os.path.basename(filename) == "water_records.json":
            return json.load(file, parse_float=record_number, parse_constant=reject_json_constant)
        return json.load(file, parse_constant=reject_json_constant)


# Reserve the records file for one writer until its file handle closes.
def start_save(path):
    if os.name == "nt":
        # Windows removes this exclusive marker even if the program stops mid-save.
        return os.open(path + ".saving", os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_TEMPORARY)
    lock = os.open(path + ".lock", os.O_CREAT | os.O_RDWR, 0o600)
    try:
        os.lockf(lock, os.F_TLOCK, 1)
    except OSError:
        os.close(lock)
        raise
    return lock


# Write all records to a temporary file and replace the old file atomically.
def save_records(records, previous=None, create_only=False):
    path = os.path.join(project_folder, "water_records.json")
    temp_path = path + "." + os.urandom(8).hex() + ".tmp"
    temp_file = open(temp_path, "x", encoding="utf-8")
    try:
        with temp_file:
            json.dump(records, temp_file, indent=2, allow_nan=False)
        lock = start_save(path)
        try:
            if create_only and os.path.exists(path):
                return
            if previous is not None and read_records() != previous:
                raise ValueError("Another session changed the records. Select the action again to retry.")
            os.replace(temp_path, path)
        finally:
            os.close(lock)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


# Read an optional file or return its default when the file is missing.
def load_optional(filename, default):
    try:
        return load_json(filename)
    except FileNotFoundError:
        return default


# Load the fountains and check the fields needed for lookup and sorting.
def read_records():
    records = load_json("water_records.json")
    if not isinstance(records, list):
        raise ValueError("Expected a list of fountain records.")
    for index, fountain in enumerate(records, start=1):
        if not isinstance(fountain, dict):
            raise ValueError(f"Fountain record {index} must be an object.")
        for field in ("id", "location"):
            if not isinstance(fountain.get(field), str) or not fountain[field].strip():
                raise ValueError(f"Fountain record {index} needs a valid {field}.")
        fountain.setdefault("test_history", [])
        for field in ("test_history", "archived_tests"):
            tests = fountain.get(field, [])
            if not isinstance(tests, list):
                raise ValueError(f"{fountain['id']}: {field} must be a list.")
            for test in tests:
                day = test.get("date") if isinstance(test, dict) else None
                try:
                    if date.fromisoformat(day).isoformat() == day:
                        continue
                except (TypeError, ValueError):
                    pass
                raise ValueError(f"{fountain['id']}: invalid test date in {field}.")
    return records


if __name__ == "__main__":
    main()
