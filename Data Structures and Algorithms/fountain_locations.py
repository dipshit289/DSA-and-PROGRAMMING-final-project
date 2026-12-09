locations = {
    "F-0001": "Main Building (first floor entrance, near admin office)",
    "F-0002": "Multipurpose Hall (beside the student lounge)",
}


def initial_records():
    return [{"id": fountain_id, "location": name} for fountain_id, name in locations.items()]
