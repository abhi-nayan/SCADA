"""SCADA remote unit: Raspberry Pi Pico + ADS1115 + 4x LM35 + 4 relays."""
import json
import select
import sys
import time

from machine import I2C, Pin

import control

ADDR = 0x48
i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=400000)
relays = [Pin(p, Pin.OUT, value=0) for p in (10, 11, 12, 13)]  # to ULN2003A
cfg = [dict(control.DEFAULTS) for _ in range(4)]
lamp = [False] * 4


def read_temp(ch):
    # single shot, AINx to GND, +/-2.048 V, 128 samples/s
    word = 0x8000 | ((4 + ch) << 12) | (2 << 9) | 0x100 | (4 << 5) | 3
    try:
        i2c.writeto_mem(ADDR, 1, word.to_bytes(2, "big"))
        time.sleep_ms(10)
        raw = int.from_bytes(i2c.readfrom_mem(ADDR, 0, 2), "big")
    except OSError:
        return None
    if raw > 32767:
        raw -= 65536
    return raw * 2.048 / 32768 * 100  # LM35: 10 mV per degC


def handle(line):
    try:
        m = json.loads(line)
        ch = int(m["ch"])
        new = {k: float(m[k]) for k in ("sp", "lo", "hi")}
        if 0 <= ch < 4 and control.valid(new):
            cfg[ch] = new
    except (ValueError, KeyError, TypeError):
        pass  # ignore damaged commands


poll = select.poll()
poll.register(sys.stdin, select.POLLIN)
buf = ""
try:
    while True:
        while poll.poll(0):
            c = sys.stdin.read(1)
            if c == "\n":
                handle(buf)
                buf = ""
            elif len(buf) < 200:
                buf += c
        temps, alarms = [], []
        for ch in range(4):
            t = read_temp(ch)
            lamp[ch], alarm = control.step(t, lamp[ch], cfg[ch])
            relays[ch].value(lamp[ch])
            temps.append(None if t is None else round(t, 1))
            alarms.append(alarm)
        print(json.dumps({"t": temps, "relay": lamp, "alarm": alarms}))
        time.sleep(1)
finally:
    for r in relays:
        r.value(0)
