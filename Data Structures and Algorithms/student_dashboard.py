from datetime import date, timedelta
from textwrap import fill, wrap

from water_quality import evaluate_water_quality, ph_min, ph_max, turbidity_limit

due_soon_days = 14


display_width = 60


def print_wrapped(*parts, indent="", bullet=False):
    """Keep each message line inside the menu borders."""
    message = " ".join(str(part) for part in parts)
    first = indent + ("- " if bullet else "")
    rest = indent + ("  " if bullet else "")
    for line in message.split("\n"):
        print(fill(line, width=display_width, initial_indent=first,
                   subsequent_indent=rest, break_on_hyphens=False))


def show_header(title, divider="="):
    border = divider * display_width
    print()
    print(border)
    for line in wrap(title, width=display_width):
        print(line.center(display_width))
    print(border)


def show_section(title):
    show_header(title, "-")


# Return the stored ISO date used to sort water tests.
def test_date(test):
    return test["date"]


# Find the latest eligible active or archived test by binary search.
def latest_test(fountain, today):
    tests = fountain.get("archived_tests", []) + fountain.get("test_history", [])
    tests.sort(key=test_date)
    low = 0
    high = len(tests) - 1
    latest = None
    while low <= high:
        middle = (low + high) // 2
        if tests[middle]["date"] <= today.isoformat():
            latest = tests[middle]
            low = middle + 1
        else:
            high = middle - 1
    return latest


# Add a maintenance cycle in days or calendar months, or return None if invalid.
def due_date(start, cycle, unit):
    if type(cycle) is not int or cycle <= 0 or not start:
        return None
    try:
        start = date.fromisoformat(start)
        if unit == "days":
            return start + timedelta(days=cycle)
        if unit != "months":
            return None
        index = start.month - 1 + cycle
        year = start.year + index // 12
        month = index % 12 + 1
        day = start.day
        while day > 28:
            try:
                return date(year, month, day)
            except ValueError:
                day -= 1
        return date(year, month, day)
    except (ValueError, TypeError, OverflowError):
        return None


# Describe how soon maintenance is due relative to the dashboard date.
def due_status(due, today):
    if due is None:
        return "No maintenance record"
    days_left = (due - today).days
    if days_left < 0:
        return "Overdue"
    if days_left == 0:
        return "Due today"
    if days_left <= due_soon_days:
        return "Due soon"
    return "On schedule"


# Format a recorded date for display, with a label for a missing date.
def format_date(value):
    if value is None:
        return "Not recorded"
    return f"{value.day} {value.strftime('%B')} {value.year}"

# Display the latest water assessment and maintenance schedule for one fountain.
def view_dashboard(fountain, today):
    show_header("STUDENT DASHBOARD")
    print_wrapped(f"Fountain : {fountain['id']}")
    print_wrapped(f"Location : {fountain['location']}")

    test = latest_test(fountain, today)
    result = None
    last_test = "Not recorded"

    if test is None:
        status = "No water test recorded"
        message = "Drinkability cannot be determined: no test recorded."
        action = "Arrange and record a water test."
    else:
        last_test = format_date(date.fromisoformat(test["date"]))
        result = evaluate_water_quality(test)
        if result is None:
            status = "Needs attention - check test records"
            message = "Drinkability cannot be determined: incomplete or invalid data."
            action = "Verify the test record or arrange a repeat test."
        else:
            status = result["status"]
            action = result["action"]
            if result["ph_flag"] and result["turbidity_flag"]:
                message = "Within recorded limits; drinkability not confirmed."
            else:
                message = "Not recommended for drinking based on recorded results."

    show_section("WATER QUALITY")
    print_wrapped(f"Last test       : {last_test}")
    print_wrapped(f"Recorded status : {status}")

    if result is not None:
        ph_status = "Within set range" if result["ph_flag"] else "Outside set range"
        cloud_status = "Within set limit" if result["turbidity_flag"] else "Above set limit"
        print()
        print("Water measurements".center(display_width))
        print_wrapped(f"  Average pH         : {result['average_ph']:.2f} (Range: {ph_min} to {ph_max})")
        print_wrapped(f"  pH assessment      : {ph_status}")
        print_wrapped(f"  Average cloudiness : {result['average_turbidity']:.2f} NTU (Limit: {turbidity_limit} NTU)")
        print_wrapped(f"  Cloudiness status  : {cloud_status}")
    elif test is not None:
        print("Averages unavailable: check the test record.")

    print()
    print("Drinking-water message:")
    print_wrapped(message, indent="  ")
    print()
    print("Recommended staff action:")
    print_wrapped(action, indent="  ")
    print()
    print_wrapped("Note: pH describes acidity or alkalinity. NTU measures water cloudiness.")

    view_maintenance(fountain, today)

    show_section("ABOUT THESE RESULTS")
    print_wrapped("Based on manually entered tests, not live measurements.", indent="  ", bullet=True)
    print_wrapped("pH and cloudiness alone cannot confirm drinking-water safety.", indent="  ", bullet=True)
    print_wrapped("Follow the school's verified water-testing advice.", indent="  ", bullet=True)



def view_maintenance(fountain, today):
    show_section("MAINTENANCE")
    print_wrapped("Last cleaning:", fountain.get("last_cleaned") or "Not recorded")
    print_wrapped("Last filter replacement:", fountain.get("filter_replaced") or "Not recorded")
    condition = fountain.get("filter_condition")
    if isinstance(condition, str) and condition.strip():
        condition_text = condition.strip().capitalize()
    else:
        condition_text = "Not recorded"
    print_wrapped(f"Filter condition : {condition_text}")

    cleaning = due_date(fountain.get("last_cleaned"), fountain.get("cleaning_cycle_days"), "days")
    replacement = due_date(fountain.get("filter_replaced"), fountain.get("filter_cycle_months"), "months")

    print()
    print("Maintenance schedule".center(display_width))
    for label, due in [("Next cleaning", cleaning), ("Next filter replacement", replacement)]:
        print_wrapped(f"  {label:<24}: {format_date(due)}")
        print_wrapped(f"  {'Status':<24}: {due_status(due, today)}")

