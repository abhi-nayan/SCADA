# SCADA for Remote Industry

## Try it without hardware
    python pc/scada_gui.py --sim

## With hardware
1. Flash MicroPython on the Pico.
2. Copy `pico/control.py` and `pico/main.py` to the Pico (Thonny works), then reset it.
3. Close Thonny (it holds the serial port).
4. `pip install pyserial`
5. `python pc/scada_gui.py --port COM5` (Linux: `/dev/ttyACM0`)

After a Pico reset the limits return to defaults; press Apply again.
Wiring is in the project document.
