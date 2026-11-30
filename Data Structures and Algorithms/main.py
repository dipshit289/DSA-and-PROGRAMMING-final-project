import getpass
import json
import os
from datetime import date
#import student dashboard function
from student_dashboard import show_header, show_section, test_date, latest_test, due_date, due_status, due_soon_days
from student_dashboard import view_dashboard
#import module for main algorithm
from water_quality import evaluate_water_quality, reading_pair, number_of_readings
#importing the second algo for recommended action based upon readings
from recommended_action import recommend_action

project_folder = os.path.dirname(os.path.abspath(__file__)) #connected with def load_json; lets the program load json files from the same folder


#lets the program load json files from the same folder
def load_json(filename):
    path = os.path.join(project_folder, filename)
    with open(path, encoding="utf-8") as file:
        return json.load(file)

#creates a temp file to store recent changes then updates the old record using the changes stored in the temporary file
def save_records(records):
    path = os.path.join(project_folder, "water_records.json")
    temp_path = path + "." + os.urandom(8).hex() + ".tmp"
    temp_file = open(temp_path, "x", encoding="utf-8")
    try:
        with temp_file:
            json.dump(records, temp_file, indent=2, allow_nan=False)
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

#personnel login function
def personnel_login(users):
    show_header("Personnel Login")
    username = input("Username: ").strip()
    password = getpass.getpass("Password: ", echo_char="*")
    for account in users:
        if account["username"] == username and account["password"] == password:
            return True
    return False

#finding a fountain (linear search)
def linear_search_fountain(records, keyword):
    keyword = keyword.strip().lower()
    if keyword == "":
        return None
    for fountain in records:
        if keyword == fountain["id"].lower() or keyword in fountain["location"].lower():
            return fountain
    return None


#keep only the newest `limit` tests in the active history and MOVE the older ones to archived_tests. Nothing is deleted.
def archive_tests(fountain, limit):
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError("The archive limit must be a positive whole number.")
    history = fountain["test_history"]
    history.sort(key=test_date)
    if limit is None:
        return
    archive = fountain.setdefault("archived_tests", [])
    while len(history) > limit:
        archive.append(history.pop(0))
    archive.sort(key=test_date)

#displaying archived tests
def show_archive(fountain):
    show_header("Archived Water Tests")
    archive = fountain.get("archived_tests", [])
    if not archive:
        print("No archived water tests.")
    for test in sorted(archive, key=test_date, reverse=True):
        print("Historical readings - not the current water status:", test["date"])
        for reading in test["readings"]:
            print("pH:", reading["ph"], "| Cloudiness:", reading["turbidity"], "NTU")




#asks for a YYYY-MM-DD formatted date until valid; a blank water-test date means today.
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

#asks for a positive whole-number cycle until it produces a valid due date.
def ask_cycle(start, unit):
    while True:
        try:
            cycle = int(input("Cycle in " + unit + ": "))
            if due_date(start, cycle, unit) is not None:
                return cycle
        except ValueError:
            pass
        print("Enter a positive whole number with a valid due date.")

#asks personnel to pick the filter condition (1, 2, or 3) and returns its label.
def ask_condition():
    conditions = {"1": "NORMAL", "2": "NEEDS INSPECTION", "3": "REPLACEMENT REQUIRED"}
    while True:
        choice = input("1 Normal | 2 Needs inspection | 3 Replacement required: ").strip()
        if choice in conditions:
            return conditions[choice]
        print("Choose 1, 2, or 3.")

#records a cleaning, filter replacement, or filter condition on the fountain; returns True if saved.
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


#encoding water test (personnel function)
def encode_water_test(fountain, today, limit):
    show_header("Encode Water Test")
    day = ask_date("Test date (blank = Today): ", today, water_test=True)
    readings = []
    for number in range(1, number_of_readings + 1):
        while True:
            text = input(f"Reading {number} - ph, turbidity:")
            parts = text.split(",")
            if len(parts) == 2:
                pair = reading_pair(parts[0], parts[1])
                if pair is not None:
                    ph, turbidity = pair
                    if float(turbidity) != float("inf"):
                        readings.append({"ph": float(ph), "turbidity": float(turbidity)})
                        break
            print("Invalid reading. Enter it again.")

    test = {"date": day, "readings": readings}
    test["alert"] = evaluate_water_quality(test)["status"]
    fountain["test_history"].append(test)
    archive_tests(fountain, limit)

# Loads a JSON file or returns the default value if the file is missing.
def load_optional(filename, default):
    try:
        return load_json(filename)
    except FileNotFoundError:
        return default


# Loads the records, asks for the user's role, and runs the menu until Exit.
def main(today=None):
    if today is None:
        today = date.today()
    try:
        # Create an empty records file on the first run.
        records_path = os.path.join(project_folder, "water_records.json")
        if not os.path.exists(records_path):
            save_records([])
        records = load_json("water_records.json")
        if not isinstance(records, list):
            raise ValueError("Expected a list of fountain records.")

        # Give each fountain an empty test history if it doesn't have one yet.
        for fountain in records:
            fountain.setdefault("test_history", [])

        users = load_optional("users.json", [])
        if not users:
            print("No personnel accounts found. Personnel features unavailable.")
        # A missing archive limit means all tests stay in active history.
        settings = load_optional("settings.json", {})
        if not isinstance(settings, dict):
            raise ValueError("Expected a settings dictionary.")
        limit = settings.get("max_active_test_records")
        if limit is not None and (type(limit) is not int or limit < 1):
            raise ValueError("The archive limit must be a positive whole number.")
    except (ValueError, OSError) as error:
        print("Cannot start:", error)
        return

    show_header("School Drinking Fountain Monitor")
    show_section("Select Your Role")
    print("1. Student")
    print("2. Personnel")
    # Everyone starts in student view until a personnel login succeeds.
    is_personnel = False
    if input("Choice: ").strip() == "2":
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
            break
        # Check the role even if someone types a choice hidden from their menu.
        allowed = ["3", "4"]
        if is_personnel:
            allowed.extend(["1", "2"])
        if choice not in allowed:
            print("Invalid choice. Please try again.")
            continue
        # Find the fountain once for the selected action.
        keyword = input("Fountain ID or location: ")
        fountain = linear_search_fountain(records, keyword)
        if fountain is None:
            print("Fountain not found.")
            continue
        # Save the new test before showing the updated dashboard.
        if choice == "1":
            encode_water_test(fountain, today, limit)
            save_records(records)
            view_dashboard(fountain, today)
        elif choice == "2":
            # True means the record changed in memory and is ready to save.
            if update_maintenance(fountain, today):
                save_records(records)
                print("Maintenance record saved.")
        elif choice == "3":
            view_dashboard(fountain, today)
        elif choice == "4":
            show_archive(fountain)


# Start the menu when this file is run directly.
if __name__ == "__main__":
    main()

