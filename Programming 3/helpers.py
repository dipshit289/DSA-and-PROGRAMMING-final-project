# Labels used when displaying a ticket.
record_labels = {
    "ticket_id": "Ticket ID",
    "name": "Name",
    "block_number": "Block Number",
    "lot_number": "Lot Number",
    "contact_number": "Contact Number",
    "request_type": "Request Type",
    "description": "Description",
    "status": "Status",
    "date_created": "Date Created",
    "date_updated": "Last Updated",
}


# Displays one ticket (used in all services).
def display_record(record, show_feedback=False):
    # Print each information field using a for loop.
    print("-" * 60)
    for key in record_labels:
        # Skip keys the ticket does not have yet (date_updated on a new ticket).
        if key in record:
            print(record_labels[key].ljust(18) + ":", record[key])
    if show_feedback and record.get("feedback"):
        print("Feedback:")
        for entry in record["feedback"]:
            print(f"  [{entry['date_added']}] {entry['comment']}")
    print("-" * 60)


# Gets input and keeps asking until the user enters a value.
def get_required_input(prompt):
    while True:
        value = input(prompt).strip()
        if value != "":
            return value
        print("[!] This field cannot be blank. Please try again.")


# Finds a ticket using its ticket ID (linear search).
def find_ticket(records, ticket_id):
    for record in records:
        if record["ticket_id"] == ticket_id:
            return record
    return None


# Checks if a lot already has an unfinished request of the same type.
def find_active_request(records, block_number, lot_number, request_type, description):
    for record in records:
        if (record["block_number"] == block_number
                and record["lot_number"] == lot_number
                and record["request_type"] == request_type
                and record["status"] != "Completed"):
            # Others can include unrelated problems at the same address.
            if request_type == "Others":
                saved_description = record.get("description", "")
                if saved_description.strip().casefold() != description.strip().casefold():
                    continue
            return record
    return None


# Returns only the statuses that move the request forward.
def get_allowed_statuses(current_status):
    if current_status == "Pending":
        return ["Ongoing", "Completed"]
    elif current_status == "Ongoing":
        return ["Completed"]
    else:
        return []
