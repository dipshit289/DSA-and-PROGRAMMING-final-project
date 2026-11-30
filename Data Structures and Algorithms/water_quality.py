#main algorithm
from decimal import Decimal, InvalidOperation
from recommended_action import recommend_action

number_of_readings = 5
ph_min = Decimal("6.5")
ph_max = Decimal("8.5")
turbidity_limit = Decimal("5.0")


def reading_pair(ph, turbidity):
    try:
        ph = Decimal(str(ph))
        turbidity = Decimal(str(turbidity))
    except InvalidOperation:
        return None
    if not ph.is_finite() or not turbidity.is_finite():
        return None
    if 0 <= ph <= 14 and turbidity >= 0:
        return ph, turbidity
    return None

def evaluate_water_quality(test):
    readings = test.get("readings")
    if not isinstance(readings,list) or len(readings) != number_of_readings:
        return None
    total_ph = Decimal(0)
    total_turbidity = Decimal(0)
    for reading in readings:
        if not isinstance(reading, dict):
            return None
        pair = reading_pair(reading.get("ph"), reading.get("turbidity"))
        if pair is None:
            return None
        ph, turbidity = pair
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