# MAIN ALGORITHM (THRESHOLD-BASED AND RECOMMENDED ACTION)
from decimal import Decimal, InvalidOperation, localcontext
from recommended_action import recommend_action

number_of_readings = 5
ph_min = Decimal("6.5")
ph_max = Decimal("8.5")
turbidity_limit = Decimal("5.0")


# Return two valid decimal readings, or None for an unusable pair.
def reading_pair(ph, turbidity):
    try:
        ph = Decimal(str(ph))
        turbidity = Decimal(str(turbidity))
    except InvalidOperation:
        return None
    if not ph.is_finite() or not turbidity.is_finite():
        return None
    if ph < 0 or ph > 14 or turbidity < 0:
        return None
    for value in (ph, turbidity):
        number = float(value)
        if number == float("inf") or (number == 0 and value != 0):
            return None
    # Treat signed or unusually scaled zeros as ordinary zero.
    if ph == 0:
        ph = Decimal(0)
    if turbidity == 0:
        turbidity = Decimal(0)
    return ph, turbidity


# Keep ordinary JSON numbers numeric and preserve extra decimal digits as text.
def record_number(value):
    number = float(value)
    try:
        exact = Decimal(value)
    except InvalidOperation as error:
        raise ValueError("The measurement is outside the supported decimal range.") from error
    if Decimal(str(number)) == exact:
        return number
    return str(value)


# Assess five paired readings against the limits and return the staff action.
def evaluate_water_quality(test):
    if not isinstance(test, dict):
        return None
    readings = test.get("readings")
    if not isinstance(readings, list) or len(readings) != number_of_readings:
        return None
    pairs = []
    for reading in readings:
        if not isinstance(reading, dict):
            return None
        pair = reading_pair(reading.get("ph"), reading.get("turbidity"))
        if pair is None:
            return None
        pairs.append(pair)

    # Add the five validated pairs, then divide each total by five.
    with localcontext() as context:
        context.prec = max(context.prec, precision_for_sum(pairs))
        total_ph = Decimal(0)
        total_turbidity = Decimal(0)
        for ph, turbidity in pairs:
            total_ph += ph
            total_turbidity += turbidity
        average_ph = total_ph / number_of_readings
        average_turbidity = total_turbidity / number_of_readings

    ph_flag = 0
    turbidity_flag = 0
    if ph_min <= average_ph <= ph_max:
        ph_flag = 1
    if average_turbidity <= turbidity_limit:
        turbidity_flag = 1
    status, action = recommend_action(ph_flag, turbidity_flag)
    return {"average_ph": average_ph, "average_turbidity": average_turbidity,
            "ph_flag": ph_flag, "turbidity_flag": turbidity_flag,
            "status": status, "action": action}


# Allow enough decimal places for the largest and smallest values in this test.
def precision_for_sum(pairs):
    highest_place = 0
    lowest_place = 0
    for pair in pairs:
        for value in pair:
            highest_place = max(highest_place, value.adjusted())
            lowest_place = min(lowest_place, value.as_tuple().exponent)
    return highest_place - lowest_place + 3  # Extra digits for the sum and division.
