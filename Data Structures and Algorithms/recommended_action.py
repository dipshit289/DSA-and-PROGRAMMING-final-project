
def recommend_action(ph_flag, turbidity_flag):

    #Check the water status and recommended action based on the pH and turbidity results.
    #1 = pH and turbidity is within the set range
    #0 = pH and turbidity is outside the set range

    # Check both water quality conditions
    if ph_flag == 1 and turbidity_flag == 1:
        status = "Within recorded test limits"
        action = "Continue routine testing and scheduled maintenance."

    # Check if only turbidity is above the limit
    elif ph_flag == 1 and turbidity_flag == 0:
        status = "Do not use - high cloudiness (particulate warning)"
        action = (
            "Inspect the water line and sediment filter. Flush the line "
            "or replace a clogged filter as indicated, then retest."
        )

    # Check if only pH is outside the range
    elif ph_flag == 0 and turbidity_flag == 1:
        status = "Do not use - pH outside the set range"
        action = (
            "Check the source water and carbon or mineral cartridge. "
            "Verify the manual test result and, if a meter was used, "
            "check its calibration. Repeat the test."
        )

    # Check if both pH and turbidity are outside their limits
    elif ph_flag == 0 and turbidity_flag == 0:
        status = "Critical - do not use this fountain"
        action = (
            "Keep the fountain out of service. Have maintenance staff "
            "assess full line sanitization and multi-stage filter "
            "replacement. Retest and obtain school clearance."
        )

    return status, action
