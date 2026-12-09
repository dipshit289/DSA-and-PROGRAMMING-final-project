# Map the two water-test flags to a dashboard status and a staff action.
def recommend_action(ph_flag, turbidity_flag):
    # Each flag is 1 for within limits or 0 for outside limits.
    if type(ph_flag) is not int or ph_flag not in (0, 1):
        raise ValueError("ph_flag must be 0 or 1.")
    if type(turbidity_flag) is not int or turbidity_flag not in (0, 1):
        raise ValueError("turbidity_flag must be 0 or 1.")

    actions = {
        (1, 1): ("Within recorded test limits",
                 "Continue routine tests and maintenance."),
        (1, 0): ("Do not use - high cloudiness (particulate warning)",
                 "Check the line and sediment filter.\nFlush or replace as needed, then retest."),
        (0, 1): ("Do not use - pH outside the set range",
                 "Check the source, cartridge and test accuracy.\nRetest before use."),
        (0, 0): ("Critical - do not use this fountain",
                 "Keep out of service. Have staff assess the line and filters.\nRetest and get school clearance."),
    }
    status, action = actions[(ph_flag, turbidity_flag)]
    return status, action
