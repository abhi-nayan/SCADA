"""Control rules shared by the Pico firmware and the PC simulator."""
HYST = 0.5  # degC band around the set point, stops relay chatter
DEFAULTS = {"sp": 40.0, "lo": 15.0, "hi": 60.0}


def valid(cfg):
    return 2 <= cfg["lo"] < cfg["sp"] < cfg["hi"] <= 100


def step(temp, lamp_on, cfg):
    """Return (lamp_on, alarm) for one channel."""
    if temp is None or not 1.0 <= temp <= 150.0:
        return False, "FAULT"
    if temp >= cfg["hi"]:
        return False, "HIGH"
    if temp >= cfg["sp"] + HYST:
        lamp_on = False
    elif temp <= cfg["sp"] - HYST:
        lamp_on = True
    return lamp_on, "LOW" if temp <= cfg["lo"] else "OK"
