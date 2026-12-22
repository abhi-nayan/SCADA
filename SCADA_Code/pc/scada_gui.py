"""SCADA master station: live display, limits, alarms and SQLite logging.

Run:  python scada_gui.py --port COM5     (real hardware)
      python scada_gui.py --sim           (no hardware needed)
"""
import argparse
import json
import random
import sqlite3
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

sys.path.append(str(Path(__file__).resolve().parent.parent / "pico"))
import control


class SerialLink:
    def __init__(self, port):
        import serial
        self.ser = serial.Serial(port, 115200, timeout=0, write_timeout=1)
        self.buf = b""

    def read(self):
        self.buf += self.ser.read(self.ser.in_waiting)
        *lines, self.buf = self.buf.split(b"\n")
        out = []
        for line in lines:
            try:
                d = json.loads(line)
                if all(len(d[k]) == 4 for k in ("t", "relay", "alarm")):
                    out.append(d)
            except (ValueError, KeyError, TypeError):
                pass
        return out

    def send(self, msg):
        self.ser.write((json.dumps(msg) + "\n").encode())


class SimLink:
    def __init__(self):
        self.t = [25.0, 30.0, 35.0, 45.0]
        self.lamp = [False] * 4
        self.cfg = [dict(control.DEFAULTS) for _ in range(4)]

    def read(self):
        alarms = []
        for i in range(4):
            self.t[i] += (0.8 if self.lamp[i] else -0.5) + random.uniform(-0.1, 0.1)
            self.lamp[i], a = control.step(self.t[i], self.lamp[i], self.cfg[i])
            alarms.append(a)
        return [{"t": [round(x, 1) for x in self.t],
                 "relay": list(self.lamp), "alarm": alarms}]

    def send(self, m):
        self.cfg[m["ch"]] = {k: m[k] for k in ("sp", "lo", "hi")}


class App:
    def __init__(self, root, link, db_path="scada_log.db"):
        self.root, self.link = root, link
        self.db = sqlite3.connect(db_path)
        self.db.execute("CREATE TABLE IF NOT EXISTS log("
                        "ts TEXT, ch INTEGER, temp REAL, lamp INTEGER, alarm TEXT)")
        self.alarm_state = ["OK"] * 4
        self.last_rx = time.time()
        root.title("SCADA - Remote Industry Monitor")
        for col, name in enumerate(["Zone", "Temp (°C)", "Lamp", "Status",
                                    "Low", "Set point", "High", ""]):
            tk.Label(root, text=name, font=("", 10, "bold")).grid(row=0, column=col, padx=8)
        self.rows = []
        for ch in range(4):
            tk.Label(root, text=f"Zone {ch + 1}").grid(row=ch + 1, column=0, pady=4)
            labels = [tk.Label(root, text="--", width=9) for _ in range(3)]
            for col, lab in enumerate(labels, 1):
                lab.grid(row=ch + 1, column=col)
            entries = []
            for col, key in enumerate(("lo", "sp", "hi"), 4):
                e = tk.Entry(root, width=6)
                e.insert(0, control.DEFAULTS[key])
                e.grid(row=ch + 1, column=col)
                entries.append(e)
            tk.Button(root, text="Apply", command=lambda c=ch: self.apply(c)).grid(
                row=ch + 1, column=7, padx=6)
            self.rows.append((labels, entries))
        self.link_label = tk.Label(root, text="Waiting for data")
        self.link_label.grid(row=5, column=0, columnspan=8, pady=6)
        self.tick()

    def apply(self, ch):
        try:
            lo, sp, hi = (float(e.get()) for e in self.rows[ch][1])
            cfg = {"lo": lo, "sp": sp, "hi": hi}
            if not control.valid(cfg):
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid limits", "Need 2 <= Low < Set point < High <= 100")
            return
        try:
            self.link.send({"ch": ch, **cfg})
        except OSError as err:
            messagebox.showerror("Link error", str(err))

    def show(self, d):
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        for ch in range(4):
            temp, on, alarm = d["t"][ch], d["relay"][ch], d["alarm"][ch]
            temp_l, lamp_l, status_l = self.rows[ch][0]
            temp_l.config(text="--" if temp is None else f"{temp:.1f}")
            lamp_l.config(text="ON" if on else "OFF")
            status_l.config(text=alarm, bg="#2e7d32" if alarm == "OK" else "#c62828", fg="white")
            if alarm != "OK" and alarm != self.alarm_state[ch]:
                self.root.bell()
            self.alarm_state[ch] = alarm
            self.db.execute("INSERT INTO log VALUES(?,?,?,?,?)", (now, ch + 1, temp, on, alarm))
        self.db.commit()

    def tick(self):
        try:
            for d in self.link.read():
                self.show(d)
                self.last_rx = time.time()
                self.link_label.config(text="Link OK", fg="green")
        except OSError:
            self.link_label.config(text="Serial error: reconnect and restart", fg="red")
        if time.time() - self.last_rx > 5:
            self.link_label.config(text="NO DATA from remote unit", fg="red")
        self.root.after(1000, self.tick)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--port")
    group.add_argument("--sim", action="store_true")
    args = ap.parse_args()
    root = tk.Tk()
    App(root, SimLink() if args.sim else SerialLink(args.port))
    root.mainloop()
