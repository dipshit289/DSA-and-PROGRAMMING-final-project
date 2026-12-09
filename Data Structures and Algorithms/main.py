from fountain_locations import initial_records, locations
import getpass
import json
import os
from copy import deepcopy # For qol, basically tells the program to remember what the fountain records looked like before an edit to avoid overwriting
from datetime import date, datetime
from student_dashboard import (
    due_date, due_status, due_soon_days, latest_test, show_header, show_section,
    print_wrapped, test_date, view_dashboard, view_maintenance,
)
from water_quality import evaluate_water_quality, reading_pair, number_of_readings, record_number


project_folder = os.path.dirname(os.path.abspath(__file__))


# Check the entered username and password against the personnel accounts.
def personnel_login(users):
    show_header("PERSONNEL LOGIN")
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
    show_header("ARCHIVED WATER TESTS")
    archive = fountain.get("archived_tests", [])
    if not archive:
        print("No archived water tests.")
    for test in sorted(archive, key=test_date, reverse=True):
        print_wrapped("Historical readings - not the current water status:", test["date"])
        readings = test.get("readings")
        if evaluate_water_quality(test) is None:
            print("Incomplete or invalid readings. Check the archived record.")
        if isinstance(readings, list):
            for reading in readings:
                if isinstance(reading, dict):
                    print_wrapped("pH:", reading.get("ph", "Missing"),
                          "| Cloudiness:", reading.get("turbidity", "Missing"), "NTU")


# Read an ISO date, defaulting a blank water-test date to today.
def ask_date(prompt, today, water_test=False):
    while True:
        text = input(prompt).strip()
        if text == "" and water_test:
            return today.isoformat()
        try:
            entered = datetime.strptime(text, "%Y-%m-%d").date()
            if water_test or entered <= today:
                return entered.isoformat()
        except ValueError:
            pass
        print_wrapped("Enter a valid YYYY-MM-DD date. Completed maintenance cannot be in the future.")


# Read a positive maintenance interval that produces a valid due date.
def ask_cycle(start, unit):
    if due_date(start, 1, unit) is None:
        raise ValueError("No valid cycle is possible for this start date and unit.")
    meaning = "days until the next cleaning" if unit == "days" else "months until the next filter replacement"
    while True:
        try:
            cycle = int(input(f"Cycle in {unit} ({meaning}): "))
            if due_date(start, cycle, unit) is not None:
                return cycle
        except ValueError:
            pass
        print("Enter a positive whole number with a valid due date.")


# Prompt for a filter condition and return its stored label.
def ask_condition():
    conditions = {"1": "NORMAL", "2": "NEEDS INSPECTION", "3": "REPLACEMENT REQUIRED"}
    while True:
        print("\n  [1] Normal")
        print("  [2] Needs inspection")
        print("  [3] Replacement required")
        choice = input("\nSelect condition (1-3): ").strip()
        if choice in conditions:
            return conditions[choice]
        print("Choose 1, 2, or 3.")


# Record a maintenance change in memory and return whether it needs saving.
def update_maintenance(fountain, today):
    show_header("UPDATE MAINTENANCE")
    print("  [1] Record cleaning")
    print("  [2] Replace filter")
    print("  [3] Record filter condition")
    task = input("\nSelect an option (1-3): ").strip()
    if task == "1":
        start = ask_date("Cleaning date (YYYY-MM-DD): ", today)
        cycle = ask_cycle(start, "days")
        fountain["last_cleaned"] = start
        fountain["cleaning_cycle_days"] = cycle
    elif task == "2":
        start = ask_date("Replacement date (YYYY-MM-DD): ", today)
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
    day = ask_date("Test date [YYYY-MM-DD, blank = today]: ", today, water_test=True)
    readings = []
    for number in range(1, number_of_readings + 1):
        while True:
            text = input(f"  Reading {number}/5 (pH, turbidity): ")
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
            save_records(initial_records(), create_only=True)
        read_records()
        users = load_optional("users.json", [])
        if not isinstance(users, list):
            raise ValueError("Expected a list of personnel accounts.")
        if not users:
            print("\nNo personnel accounts found. Personnel features unavailable.\n")
        settings = load_optional("settings.json", {})
        if not isinstance(settings, dict):
            raise ValueError("Expected a settings dictionary.")
        limit = settings.get("max_active_test_records")
        validate_limit(limit)
    except (ValueError, OSError) as error:
        print_wrapped("Cannot start:", error)
        return

    try:
        run_menu(users, today, limit)
    except (EOFError, KeyboardInterrupt):
        print("\nClosing the fountain monitor.")


def choose_role(users):
    show_section("SELECT YOUR ROLE")
    print("[1] Student")
    print("[2] Personnel")
    while True:
        role = input("Select a role (1-2): ").strip()
        if role == "1":
            return False
        if role == "2":
            break
        print("Invalid choice.")
    if users:
        for attempt in range(1, 4):
            if personnel_login(users):
                return True
            print(f"Invalid credentials (attempt {attempt} of 3).")
    print("Opening student menu.")
    return False


def select_fountain(records):
    if not records:
        print("No fountain locations recorded.")
        return None
    show_section("FOUNTAIN LOCATIONS")
    for number, fountain in enumerate(records, 1):
        print_wrapped(f"[{number}] {fountain['location']} ({fountain['id']})")
    while True:
        choice = input(f"Select a location (1-{len(records)}, Enter to return): ").strip()
        if not choice:
            return None
        if choice.isascii() and choice.isdecimal() and len(choice) <= len(str(len(records))):
            number = int(choice)
            if 1 <= number <= len(records):
                return records[number - 1]
        print("Invalid location number.")


def dashboard_options(fountain, today):
    view_dashboard(fountain, today)
    while True:
        show_section("DASHBOARD OPTIONS")
        print("[1] View Maintenance Record")
        print("[2] View Active Test Results")
        print("[3] Back to Menu")
        choice = input("Select an option (1-3): ").strip()
        if choice == "3":
            return
        if choice == "1":
            view_maintenance(fountain, today)
        elif choice == "2":
            show_section("ACTIVE TEST RESULTS")
            tests = sorted(fountain.get("test_history", []), key=test_date, reverse=True)
            if not tests:
                print("No active test results.")
            for test in tests:
                result = evaluate_water_quality(test)
                print_wrapped(test["date"], "|", result["status"] if result else "Incomplete or invalid readings")
                if result:
                    print_wrapped(f"  Average pH: {result['average_ph']:.2f} | Cloudiness: {result['average_turbidity']:.2f} NTU")
        else:
            print("Invalid choice.")


def run_menu(users, today, limit):
    show_header("SCHOOL DRINKING FOUNTAIN MONITOR")
    is_personnel = choose_role(users)
    while True:
        if is_personnel:
            show_header("PERSONNEL MENU")
            options = ["Encode New Water Test", "Update Maintenance Records", "View Student Dashboard",
                       "View Archived Tests", "Show Water Fountains Map", "Logout", "Exit"]
        else:
            show_header("STUDENT MENU")
            options = ["View Student Dashboard", "View Archived Tests", "Show Water Fountains Map", "Exit"]
        for number, label in enumerate(options, 1):
            print(f"[{number}] {label}")
        choice = input(f"Select an option (1-{len(options)}): ").strip()
        if choice not in [str(number) for number in range(1, len(options) + 1)]:
            print("Invalid choice.")
            continue
        action = options[int(choice) - 1]
        if action == "Show Water Fountains Map":
            try:
                from fountain_map import show_water_fountains_map
                show_water_fountains_map()
            except (ImportError, OSError) as error:
                print_wrapped("Cannot open fountain map:", error)
            continue
        if action == "Exit":
            show_header("Thank you for using the Water Safety Monitoring System.")
            return
        if action == "Logout":
            print("Logged out.")
            is_personnel = choose_role(users)
            continue
        try:
            records = read_records()  # Pick up edits saved since the last menu choice.
        except (ValueError, OSError) as error:
            print_wrapped("Cannot read fountain records:", error)
            continue
        fountain = select_fountain(records)
        if fountain is None:
            continue
        if action == "View Student Dashboard":
            dashboard_options(fountain, today)
            continue
        if action == "View Archived Tests":
            show_archive(fountain)
            continue

        # Keep a separate copy from before the edit so save_records can detect conflicts.
        previous = deepcopy(records)
        try:
            if action == "Encode New Water Test":
                encode_water_test(fountain, today, limit)
                save_records(records, previous)
                view_dashboard(fountain, today)
            elif action == "Update Maintenance Records":
                if update_maintenance(fountain, today):
                    save_records(records, previous)
                    print("Maintenance record saved.")
        except (ValueError, OSError) as error:
            print_wrapped("Change could not be saved:", error)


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
    by_id = {}
    for fountain in records:
        fountain_id = fountain["id"]
        if fountain_id not in locations or fountain_id in by_id:
            raise ValueError(f"Unknown or duplicate fountain ID: {fountain_id}")
        fountain["location"] = locations[fountain_id]
        by_id[fountain_id] = fountain
    for fountain in initial_records():
        fountain.setdefault("test_history", [])
        by_id.setdefault(fountain["id"], fountain)
    return [by_id[fountain_id] for fountain_id in locations]


if __name__ == "__main__":
    main()
