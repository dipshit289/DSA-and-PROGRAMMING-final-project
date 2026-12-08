from datetime import datetime as dt

from helpers import (
    display_record,
    find_active_request,
    get_required_input,
)
from storage import save_records


# Each request type has its own prefix and number sequence.
def generate_ticket_id(records, request_type, created_at):
    prefixes = {
        "No water supply": "NW",
        "Contaminated / Discolored Water": "CW",
        "Leak or burst pipe": "LP",
        "Others": "OT",
    }

    prefix = prefixes[request_type]
    year_month = created_at.strftime("%Y%m")
    start = f"{prefix}{year_month}-"
    highest_number = 0

    for record in records:
        ticket_id = record["ticket_id"]
        if ticket_id.startswith(start):
            number = ticket_id[len(start):]
            if number.isdecimal():
                highest_number = max(highest_number, int(number))

    return f"{start}{highest_number + 1:05d}"


# Name must contain letters only (spaces, periods, and hyphens are allowed).
def get_name():
    while True:
        name = input("\nEnter your name: ").strip()
        letter_only = name.replace(" ", "").replace("-", "").replace(".", "")

        if name == "":
            print("This field cannot be blank. Please try again.")
        elif not letter_only.isalpha():
            print("Invalid Name. Use letters only (spaces, periods, and hyphens are allowed).")
        elif len(letter_only) < 2:
            print("Invalid Name. It must have at least 2 letters.")
        else:
            return name


# Choose block number from the list.
def choose_block_number():
    while True:
        print("\nChoose Block Number: ")
        print("[1] Block 10", "\n[2] Block 19", "\n[3] Block 35",
              "\n[4] Block 39A", "\n[5] Block 39B")

        choice = input("\nEnter block number: ").strip()

        if choice == "1":
            return "10"
        elif choice == "2":
            return "19"
        elif choice == "3":
            return "35"
        elif choice == "4":
            return "39A"
        elif choice == "5":
            return "39B"
        else:
            print("Invalid Block Number. Please try again")


# For lot number, digits only (1-36) are accepted.
def get_lot_number():
    while True:
        lot_number = input("\nEnter your lot number (1-36): ").strip()
        if lot_number == "":
            print("This field cannot be blank. Please try again.")
        elif not lot_number.isdecimal():
            print("Invalid Lot Number. Use Numbers only.")
        elif len(lot_number.lstrip("0")) > 2 or not 1 <= int(lot_number.lstrip("0") or "0") <= 36:
            print("Invalid Lot Number. Enter number 1-36")
        else:
            return str(int(lot_number.lstrip("0")))  # Removes leading zeros: "007" -> "7".


# Enter the 10 digits after +63, starting with 9.
def get_contact_number():
    while True:
        contact_number = input("\nEnter your contact number (+63): (e.g., 9012345677): ").strip()
        if contact_number == "":
            print("This field cannot be blank. Please try again.")
        elif (not contact_number.isdecimal() or len(contact_number) != 10
              or not contact_number.startswith("9")):
            print("Invalid Number. It must be 10 digits and start with 9.")
        else:
            return contact_number


# Automatically categorize the request based on the description
def categorize_request(description):
    text = description.lower()

    # Treat common punctuation as spaces so "leak!" matches "leak".
    for mark in ".,!?;:/()-":
        text = text.replace(mark, " ")

    text = " " + " ".join(text.split()) + " "

    keywords = {
        "No water supply": [
            "no water", "no supply", "outage", "walang tubig",
            "nawalan ng tubig",
        ],
        "Contaminated / Discolored Water": [
            "dirty", "contaminated", "discolored", "madumi",
            "putik", "malabo",
        ],
        "Leak or burst pipe": [
            "leak", "leaks", "leaking", "burst pipe", "tulo",
            "tumutulo", "basag", "butas", "sumabog",
        ],
    }

    matches = []

    for category, phrases in keywords.items():
        for phrase in phrases:
            if " " + phrase + " " in text:
                matches.append(category)
                break

    if len(matches) == 1:
        return matches[0]

    return None

# Ask the user to choose a request type.
def choose_request_type():
    while True:
        print("\nRequest Type:")
        print("[1] No water supply", "\n[2] Contaminated / Discolored Water",
              "\n[3] Leak or burst pipe", "\n[4] Others")
        choice = input("\nPlease choose a request type: ").strip()

        if choice == "1":
            return "No water supply"
        elif choice == "2":
            return "Contaminated / Discolored Water"
        elif choice == "3":
            return "Leak or burst pipe"
        elif choice == "4":
            return "Others"
        else:
            print("Invalid Choice. Please try again.")


# Build the new ticket with its ID, initial status and creation time.
def build_request_record(records, name, block_number, lot_number, contact_number,
                         request_type, description):
    created_at = dt.now()
    ticket_id = generate_ticket_id(records, request_type, created_at)
    date_created = created_at.strftime("%m/%d/%Y, %I:%M:%S %p")

    return {
        "ticket_id": ticket_id,
        "name": name,
        "lot_number": lot_number,
        "block_number": block_number,
        "contact_number": contact_number,
        "request_type": request_type,
        "description": description,
        "status": "Pending",
        "date_created": date_created
    }


# 1. CREATE REQUEST
def create_request(records, records_file):
    print("\n" + "=" * 60)
    print("CREATE REQUEST".center(60))
    print("=" * 60)

    name = get_name()
    block_number = choose_block_number()
    lot_number = get_lot_number()
    contact_number = get_contact_number()

    # get the problem description and categorize the request based on the description
    description = get_required_input("\nEnter a short description of the problem: ")

    request_type = categorize_request(description)

    if request_type is not None:
        print(f"\nAutomatically Categorized: {request_type}")
    else:
        print("\nPlease choose the category that best fits your main problem.")
        print("If none of the categories fit, choose [4] Others.")
        request_type = choose_request_type()

    # Check for a duplicate request.
    existing = find_active_request(records, block_number, lot_number, request_type, description)
    if existing is not None:
        print("\n[!] This lot already has an active request for this problem.")
        print("No new ticket was created.")
        return

    new_record = build_request_record(records, name, block_number, lot_number,
                                      contact_number, request_type, description)

    # Save the new record to the JSON file.
    records.append(new_record)
    save_records(records, records_file)

    print("\nRequest Created Successfully!")
    display_record(new_record)

