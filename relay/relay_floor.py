"""Shared counter validation, independent of devices and keys."""
def resolve_floor(counter, expected_floor=None):
    if type(counter) is not int or not 1<=counter<65534:
        raise ValueError("Μη έγκυρος κύριος μετρητής.")
    floor=counter-1 if expected_floor is None else expected_floor
    if type(floor) is not int or not 0<=floor<counter:
        raise ValueError("Ο αναμενόμενος υφιστάμενος μετρητής πρέπει να είναι 0 <= floor < counter.")
    return floor
