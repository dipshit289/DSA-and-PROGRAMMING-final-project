# Map the two water-test flags to a dashboard status and a staff action.
def recommend_action(ph_flag, turbidity_flag):
    # Each flag is 1 for within limits or 0 for outside limits.
    if type(ph_flag) is not int or ph_flag not in (0, 1):
        raise ValueError("ph_flag must be 0 or 1.")
    if type(turbidity_flag) is not int or turbidity_flag not in (0, 1):
        raise ValueError("turbidity_flag must be 0 or 1.")

    actions = {
        (1, 1): ("Within recorded test limits",
                 "Continue routine testing and scheduled maintenance."),
        (1, 0): ("Do not use - high cloudiness (particulate warning)",
                 "Inspect the water line and sediment filter. Flush the line "
                 "or replace a clogged filter as indicated, then retest."),
        (0, 1): ("Do not use - pH outside the set range",
                 "Check the source water and carbon or mineral cartridge. "
                 "Verify the manual test result and, if a meter was used, "
                 "check its calibration. Repeat the test."),
        (0, 0): ("Critical - do not use this fountain",
                 "Keep the fountain out of service. Have maintenance staff "
                 "assess full line sanitization and multi-stage filter "
                 "replacement. Retest and obtain school clearance."),
    }
    status, action = actions[(ph_flag, turbidity_flag)]
    return status, action
