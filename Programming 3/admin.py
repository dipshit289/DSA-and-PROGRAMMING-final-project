import getpass
import json
import os
from datetime import datetime as dt
from helpers import (
    display_record,
    find_ticket,
    get_allowed_statuses,
    record_labels,
    get_required_input,
)
from storage import save_records

# Mainly used in change_admin_password and check_admin_login for validating password
def read_password(prompt):
    try:
        return getpass.getpass(prompt, echo_char="*")
    except TypeError:
        return getpass.getpass(prompt)

# Group usable accounts by username so duplicate names can be detected.
def accounts_by_username(accounts):
    matches = {}
    for account in accounts:
        if not isinstance(account, dict):
            continue
        name = account.get("username")
        password = account.get("password")
        if not isinstance(name, str) or not name.strip():
            continue
        if not isinstance(password, str) or not password:
            continue
        name = name.strip()
        if name not in matches:
            matches[name] = []
        matches[name].append(account)
    return matches


def check_admin_login(admin_file):
    """Check the administrator's username and password."""
    if not os.path.exists(admin_file):
        print("admin_info.json was not found.")
        return False

    try:
        with open(admin_file, "r") as af:
            admin_info = json.load(af)
    except (OSError, ValueError):
        print("Could not read admin_info.json.")
        return False

    if not isinstance(admin_info, list):
        print("Invalid admin account file.")
        return False

    by_name = accounts_by_username(admin_info)
    if not by_name:
        print("No usable admin accounts found.")
        return False

    print("\n" + "=" * 60)
    print("Admin login required.".center(60))
    print("=" * 60)

    # Ask for username until a valid one is entered.
    while True:
        username = input("\nEnter your username: ").strip()
        if username == "":
            print("Do not leave this blank! Please enter a username.")
            continue

        matches = by_name.get(username, [])
        if not matches:
            print("Invalid username. Please try again.")
            continue
        if len(matches) > 1:
            print("Multiple admin accounts use this username. Check the account file.")
            return False

        account_found = matches[0]
        break

    # Hide the password while typing. Use a fallback for older Python versions.

    while True:
        password = read_password("\nEnter admin password: ")
        if password == "":
            print("Do not leave this blank! Please enter a password.")
            continue
        # Keep asking until the correct password is entered.
        if account_found.get("password") == password:
            print("Login successful.")
            print("You now have Administrative Access.")
            return account_found["username"].strip()
        else:
            print("Password invalid. Please try again.")


# 2. VIEW RECORDS
def view_records(records):
    print("\n" + "=" * 60)
    print("VIEW RECORDS".center(60))
    print("=" * 60)

    # Check if there are records.
    if len(records) == 0:
        print("Records not found.")
        return

    # Ask which records to show.
    while True:
        print("\nSelect Which Record to View")
        print("[1] All", "\n[2] Pending", "\n[3] Ongoing", "\n[4] Completed")

        choice = input("\nSelected record: ").strip()

        if choice == "1":
            selected_record = "All"
            break
        elif choice == "2":
            selected_record = "Pending"
            break
        elif choice == "3":
            selected_record = "Ongoing"
            break
        elif choice == "4":
            selected_record = "Completed"
            break
        else:
            print("Invalid choice. Please try again.")

    # Show matching records.
    found_count = 0
    for record in records:
        if selected_record == "All" or record["status"] == selected_record:
            display_record(record, show_feedback=True)
            found_count += 1

    if found_count == 0:
        print(f"No {selected_record} records found")

    # Count each status.
    pending = 0
    ongoing = 0
    completed = 0

    for record in records:
        status = record["status"]

        if status == "Pending":
            pending += 1
        elif status == "Ongoing":
            ongoing += 1
        elif status == "Completed":
            completed += 1

    # Display summary.
    print("Total:", len(records), "| Pending:", pending,
          "| Ongoing:", ongoing, "| Completed:", completed)
    print("=" * 60)


# 3. SEARCH / FILTER TICKETS
def search_ticket(records):
    print("\n" + "=" * 60)
    print("SEARCH / FILTER TICKETS".center(60))
    print("=" * 60)

    # Choose which record data to filter.
    while True:
        print("[1] Ticket ID", "\n[2] Name", "\n[3] Block Number",
              "\n[4] Lot Number", "\n[5] Request Type", "\n[6] Status")
        choice = input("\nChoose a filter: ").strip()

        if choice == "1":
            filter_key = "ticket_id"
            break
        elif choice == "2":
            filter_key = "name"
            break
        elif choice == "3":
            filter_key = "block_number"
            break
        elif choice == "4":
            filter_key = "lot_number"
            break
        elif choice == "5":
            filter_key = "request_type"
            break
        elif choice == "6":
            filter_key = "status"
            break
        else:
            print("Invalid Choice. Please try again.")

    # Get the value for the selected filter.
    if filter_key == "ticket_id":
        filter_value = input("\nEnter ticket ID: ").strip().upper()
        while filter_value == "":
            print("This field cannot be blank. Please try again.")
            filter_value = input("\nEnter ticket ID: ").strip().upper()

    elif filter_key == "name":
        filter_value = input("\nEnter name or part of name: ").strip().lower()
        while filter_value == "":
            print("This field cannot be blank. Please try again.")
            filter_value = input("\nEnter name or part of name: ").strip().lower()

    elif filter_key == "lot_number":
        while True:
            filter_value = input("\nEnter lot number (1-36): ").strip()
            if filter_value == "":
                print("This field cannot be blank. Please try again.")
            elif not filter_value.isdecimal():
                print("Invalid Lot Number. Use Numbers only.")
            elif len(filter_value.lstrip("0")) > 2 or not 1 <= int(filter_value.lstrip("0") or "0") <= 36:
                print("Invalid Lot Number. Enter number 1-36")
            else:
                filter_value = str(int(filter_value.lstrip("0")))
                break
    else:
        # Use the same block, request type, and status choices.
        if filter_key == "block_number":
            options = ["10", "19", "35", "39A", "39B"]
        elif filter_key == "request_type":
            options = ["No water supply", "Contaminated / Discolored Water",
                       "Leak or burst pipe", "Others"]
        else:
            options = ["Pending", "Ongoing", "Completed"]

        while True:
            print("Choose " + record_labels[filter_key] + ":")
            option_number = 1
            filter_options = {}

            for option in options:
                filter_options[str(option_number)] = option
                if filter_key == "block_number":
                    print(f"[{option_number}] Block {option}")
                else:
                    print(f"[{option_number}] {option}")
                option_number += 1

            choice = input("\nEnter your choice: ").strip()
            if choice in filter_options:
                filter_value = filter_options[choice]
                break
            else:
                print("Invalid Choice. Please try again.")

    # Display every match in the saved record order.
    found_count = 0
    for record in records:
        if filter_key == "name":
            matches = filter_value in record["name"].lower()
        else:
            matches = record[filter_key] == filter_value

        if matches:
            display_record(record, show_feedback=True)
            found_count += 1

    if found_count == 0:
        print("No matching records found.")
    print("Number of matches:", found_count)
    print("=" * 60)


# 4. UPDATE REQUEST
def update_request(records, records_file):
    print("\n" + "=" * 60)
    print("UPDATE REQUEST".center(60))
    print("=" * 60)

    # Find the ticket ID.
    ticket_id = input("\nEnter ticket ID: ").strip().upper()
    record = find_ticket(records, ticket_id)

    if record is None:
        print("Ticket Not Found")
        return

    display_record(record, show_feedback=True)

    # Completed requests have no further status action.
    if record["status"] == "Completed":
        print("This request is already Completed. No further status action is available.")
        return

    # Number only the allowed next statuses.
    allowed_statuses = get_allowed_statuses(record["status"])
    if len(allowed_statuses) == 0:
        print("Invalid current status. No changes were made.")
        return

    print("Update Status:")
    status_options = {}
    option_number = 1
    for status in allowed_statuses:
        print(f"[{option_number}] {status}")
        status_options[str(option_number)] = status
        option_number += 1

    choice = input("\nChoose new Status: ").strip()
    if choice not in status_options:
        print("Invalid Choice. No changes were made.")
        return
    new_status = status_options[choice]

    # Update the record.
    record["status"] = new_status
    # Include the date and time when the record was updated.
    record["date_updated"] = dt.now().strftime("%m/%d/%Y, %I:%M:%S %p")

    # Save changes to the JSON file.
    save_records(records, records_file)

    print("Record Updated Successfully!")
    display_record(record, show_feedback=True)


# ADDITIONAL FUNCTION: FEEDBACKS/ADDITIONAL INFO ABOUT THE TICKET
def add_feedback(records, records_file):
    print("\n" + "=" * 60)
    print("ADD FEEDBACK".center(60))
    print("=" * 60)

    ticket_id = input("\nEnter ticket ID: ").strip().upper()
    record = find_ticket(records, ticket_id)

    if record is None:
        print("Ticket Not Found")
        return

    display_record(record, show_feedback=True)
    comment = get_required_input("\nEnter a feedback or additional information: ")

    # create a list when this ticket receives its first feedback
    if "feedback" not in record:
        record["feedback"] = []

    # keep earlier comments and add the new one in the end
    record["feedback"].append({
        "comment": comment,
        "date_added": dt.now().strftime("%m/%d/%Y, %I:%M:%S %p"),
    })
    save_records(records, records_file)
    print("Feedback Added Successfully!")


# ADDITIONAL FUNCTION: QUARTERLY REPORTS

# Self-explanatory; gathering quarterly records in records file
def get_quarter_records(records, year, quarter, as_of=None):
    first_month = (quarter - 1) * 3 + 1
    last_month = first_month + 2
    quarter_records = []
    invalid_dates = 0

    for record in records:
        try:
            date_created = dt.strptime(record.get("date_created"), "%m/%d/%Y, %I:%M:%S %p")
        except (ValueError, TypeError):
            invalid_dates += 1
            continue

        if as_of is not None and date_created > as_of:
            continue

        if date_created.year == year and first_month <= date_created.month <= last_month:
            quarter_records.append(record)

    if invalid_dates:
        print(f"Tickets excluded because their creation date is missing or invalid: {invalid_dates}")
    return quarter_records


# Summarizing the quarterly records
def summarize_quarter(quarter_records):
    households = []
    missing_locations = 0
    category_counts = {
        "No water supply": 0,
        "Contaminated / Discolored Water": 0,
        "Leak or burst pipe": 0,
        "Others": 0,
    }

    for record in quarter_records:
        block = str(record.get("block_number") or "").strip().upper()
        lot = str(record.get("lot_number") or "").strip().lstrip("0")
        location = [block, lot]

        if not block or not lot:
            missing_locations += 1
        elif location not in households:
            households.append(location)

        category = record.get("request_type")
        if not isinstance(category, str) or category not in category_counts:
            category = "Unclassified"
            if category not in category_counts:
                category_counts[category] = 0
        category_counts[category] += 1

    if missing_locations:
        print(f"Tickets with no identifiable household: {missing_locations}")

    return len(households), category_counts


# Handles the admin’s choices and prints the results.
def show_quarterly_report(records):
    print("\n" + "=" * 60)
    print("QUARTERLY REPORT".center(60))
    print("=" * 60)

    while True:
        year_input = input("\nEnter year (example: 2026): ").strip()
        if len(year_input) == 4 and year_input.isdecimal():
            year = int(year_input)
            if year >= 1:
                break
        print("Invalid year. Enter a four-digit year.")

    print("\n[1] January - March")
    print("[2] April - June")
    print("[3] July - September")
    print("[4] October - December")

    while True:
        choice = input("\nChoose a quarter: ").strip()
        if choice in ["1", "2", "3", "4"]:
            quarter = int(choice)
            break
        print("Invalid choice. Enter a number from 1 to 4.")

    today = dt.now()
    quarter_records = get_quarter_records(records, year, quarter, as_of=today)
    household_count, category_counts = summarize_quarter(quarter_records)

    print("\n" + "=" * 60)
    print(f"QUARTERLY REPORT | Q{quarter} {year}")

    current_quarter = (today.month - 1) // 3 + 1
    if year == today.year and quarter == current_quarter:
        print(f"Quarter to date as of {today:%m/%d/%Y}")

    print("=" * 60)
    display_quarter_summary(len(quarter_records), household_count, category_counts)

    if not quarter_records:
        print("\nNo requests recorded for this quarter.")
        return

    highest_count = max(count for category, count in category_counts.items()
                        if category != "Unclassified")
    if highest_count == 0:
        print("No classified requests for this quarter.")
        return
    print("\nMost reported problem:")
    for category, count in category_counts.items():
        if category != "Unclassified" and count == highest_count:
            print(f"  {category} ({count})")
    print("=" * 60)


# Displays the totals from summarize_quarter
def display_quarter_summary(total_requests, household_count, category_counts):
    print("Total requests:", total_requests)
    print("Households that reported:", household_count)

    print("\nRequests by problem category:")
    for category, count in category_counts.items():
        print(f"  {category}: {count}")


# ADDITIONAL FUNCTION: SHORT DASHBOARD
def show_dashboard(records):
    today = dt.now()
    quarter = (today.month - 1) // 3 + 1

    quarter_records = get_quarter_records(records, today.year, quarter, as_of=today)
    household_count, category_counts = summarize_quarter(quarter_records)

    print("\n" + "=" * 60)
    print("DASHBOARD".center(60))
    print("=" * 60)
    print(f"Q{quarter} {today.year} | As of {today:%m/%d/%Y}")
    display_quarter_summary(len(quarter_records), household_count, category_counts)
    print("=" * 60)


# Change password option for admin
def change_admin_password(admin_file, username):
    print("\n" + "=" * 60)
    print("CHANGE PASSWORD".center(60))
    print("=" * 60)

    try:
        with open(admin_file, "r") as af:
            accounts = json.load(af)
    except (OSError, ValueError):
        print("Could not read the admin account file.")
        return

    if not isinstance(accounts, list):
        print("Invalid admin account file.")
        return

    matches = accounts_by_username(accounts).get(username.strip(), [])
    if not matches:
        print("The signed-in account could not be found.")
        return
    if len(matches) > 1:
        print("Multiple admin accounts use this username. Check the account file.")
        return
    account = matches[0]

    current_password = read_password("\nEnter your current password: ")
    if current_password != account.get("password"):
        print("Incorrect current password. No changes were made.")
        return

    new_password = read_password("\nEnter your new password: ")
    if not new_password.strip():
        print("The new password cannot be blank.")
        return

    if new_password == current_password:
        print("Please choose a different password.")
        return

    confirmation = read_password("\nConfirm your new password: ")
    if confirmation != new_password:
        print("The passwords do not match. No changes were made.")
        return

    account["password"] = new_password
    temp_file = str(admin_file) + ".tmp"
    temp_created = False

    try:
        with open(temp_file, "x") as af:
            temp_created = True
            json.dump(accounts, af, indent=2)
        os.replace(temp_file, admin_file)
        temp_created = False
    except FileExistsError:
        if not temp_created:
            print("A temporary account file already exists. Check it before retrying.")
            return
        print("Could not replace the admin account file.")
        return
    except OSError:
        print("Could not save the new password.")
        return

    finally:
        if temp_created:
            try:
                os.remove(temp_file)
            except FileNotFoundError:
                pass
            except OSError:
                print("Could not remove the temporary account file:", temp_file)

    print("Password changed successfully.")

# ADMIN MENU
def admin_menu(records, records_file, admin_file, username):
    print("\n" + "=" * 60)
    print("ADMIN MENU".center(60))
    print("=" * 60)

    # Stays open until the administrator chooses logout.
    while True:
        print("\n[1] View Records", "\n[2] Search / Filter Tickets",
              "\n[3] Update Request", "\n[4] Add Feedback",
              "\n[5] Dashboard", "\n[6] Quarterly Report",
              "\n[7] Change Password", "\n[8] Logout")
        service = input("\nPlease Choose a Service: ").strip()

        if service == "1":
            view_records(records)
        elif service == "2":
            search_ticket(records)
        elif service == "3":
            update_request(records, records_file)
        elif service == "4":
            add_feedback(records, records_file)
        elif service == "5":
            show_dashboard(records)
        elif service == "6":
            show_quarterly_report(records)
        elif service == "7":
            change_admin_password(admin_file, username)
        elif service == "8":
            print("Logged out successfully.")
            return
        else:
            print("Invalid Input. Please try again")