from datetime import date, timedelta

from water_quality import evaluate_water_quality, ph_min, ph_max, turbidity_limit

due_soon_days = 14


# Print a centered heading for a menu or dashboard.
def show_header(title):
    print()
    print("=" * 40)
    print(title.center(40))
    print("=" * 40)


# Print a divider and title for a section of the display.
def show_section(title):
    print("-" * 40)
    print(title.center(40))
    print("-" * 40)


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
    show_header("Student Dashboard")
    print(f"{fountain['id']} | {fountain['location']}")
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

    print("Last water test:", last_test)
    print("Recorded water status:", status)
    if result is not None:
        ph_status = "Within set range" if result["ph_flag"] else "Outside set range"
        cloud_status = "Within set limit" if result["turbidity_flag"] else "Above set limit"
        print(f"Average acidity (pH): {result['average_ph']:.2f} | Range {ph_min} to {ph_max} | {ph_status}")
        print(f"Average cloudiness: {result['average_turbidity']:.2f} NTU | Limit {turbidity_limit} NTU | {cloud_status}")
    elif test is not None:
        print("Averages unavailable: check the test record.")
    print("Drinking-water message:", message)
    print("Action for school staff:", action)
    print("pH describes how acidic or alkaline water is. NTU is the unit used to measure water cloudiness.")

    show_section("Maintenance")
    condition = fountain.get("filter_condition")
    if isinstance(condition, str) and condition.strip():
        print("Reported filter condition:", condition.strip().capitalize())
    else:
        print("Reported filter condition: Not recorded")
    cleaning = due_date(fountain.get("last_cleaned"), fountain.get("cleaning_cycle_days"), "days")
    replacement = due_date(fountain.get("filter_replaced"), fountain.get("filter_cycle_months"), "months")
    schedule = [("Next cleaning", cleaning), ("Next filter replacement", replacement)]
    for label, due in schedule:
        print(f"{label}: {format_date(due)} | {due_status(due, today)}")

    show_section("About These Results")
    for note in ["Based on manually entered tests, not live measurements.",
                 "pH and cloudiness alone cannot confirm drinking-water safety.",
                 "Follow the school's verified water-testing advice."]:
        print(note)
