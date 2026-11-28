#!/usr/bin/env python3
"""
TBS1072B-EDU Virtual Oscilloscope  (modern UI: PySide6 + pyqtgraph)
===================================================================
Run:   python tbs1072b_scope.py        (first run installs PySide6 + pyqtgraph)

IN THE APP
  * Per channel: on/off, V/div, position buttons, coupling, probe, BW limit, invert
  * Horizontal: time/div + position buttons      * Trigger: source/slope/mode/coupling,
  * level up/down, 50%, force                    * Acquire: sample/peak/average
  * CURSORS: drag T1/T2 (time) and V1/V2 (voltage); "Find burst" snaps T1/T2 onto a
    burst and shows its width.  Readout: dT, 1/dT, T1, T2, dV, V1, V2, V@T1, V@T2
  * SCPI console (header button), Save CSV / PNG, Demo mode (no scope needed)

IN THE CODE   edit CONFIG below (sent to the scope on connect; "auto_connect": True
              + "resource" connects at startup)

FROM YOUR OWN SCRIPT (no GUI)
        from tbs1072b_scope import Scope
        s = Scope("USB0::0x0699::0x0368::C012345::INSTR")
        s.set_scale(1, 0.5); s.set_coupling(1, "AC"); s.set_timebase(1e-3)
        s.set_trigger(source="CH1", level=0.2, slope="RISe", mode="AUTO")
        t, v = s.read_channel(1); print(s.query("*IDN?")); s.send("<any SCPI>")

Needs NI-VISA (or TekVISA) for USB.
"""
import sys
import subprocess
import importlib
import csv
import time
import threading
import queue

# =============================================================== CONFIG
CONFIG = {
    "resource": "",          # e.g. "USB0::0x0699::0x0368::C012345::INSTR"  ("" = pick in app)
    "auto_connect": False,   # True = connect to "resource" at startup
    "ch": {
        1: dict(on=True, vdiv=1.0, pos=0.0, coupling="DC", probe=1, bw=False, invert=False),
        2: dict(on=True, vdiv=1.0, pos=0.0, coupling="DC", probe=1, bw=False, invert=False),
    },
    "tdiv": 1e-3,            # seconds/div
    "hpos": 0.0,             # horizontal position (s)
    "trigger": dict(source="CH1", slope="RISe", level=0.0, mode="AUTO", coupling="DC"),
    "acquire": dict(mode="SAMple", avg=16),
}
# ================================================================


def ensure(packages):
    for module, pip_name in packages:
        try:
            importlib.import_module(module)
        except ImportError:
            print(f"Installing {pip_name} ...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", pip_name])


ensure([("numpy", "numpy"), ("pyvisa", "pyvisa"), ("pyvisa_py", "pyvisa-py"), ("usb", "pyusb")])

import numpy as np
import pyvisa

PREFIXES = [(1e9, "G"), (1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "u"), (1e-9, "n")]


def eng(x, unit):
    for p, s in PREFIXES:
        if abs(x) >= p * 0.9999:
            return f"{x / p:.4g} {s}{unit}"
    return f"{x:g} {unit}"


def parse_num(s):
    """'1.5', '200m', '10us', '2k', '1e-3' -> float"""
    s = str(s).strip().replace(" ", "")
    for unit in ("Hz", "V", "s"):
        if s.endswith(unit) and len(s) > len(unit):
            s = s[:-len(unit)]
            break
    mult = {"G": 1e9, "M": 1e6, "k": 1e3, "m": 1e-3, "u": 1e-6, "\u00b5": 1e-6, "n": 1e-9}
    if s and s[-1] in mult:
        return float(s[:-1]) * mult[s[-1]]
    return float(s)


def one_two_five(lo, hi):
    vals = []
    for e in range(-9, 3):
        for m in (1, 2, 5):
            v = float(f"{m}e{e}")
            if lo * 0.999 <= v <= hi * 1.001:
                vals.append(v)
    return vals


def nearest(val, options):
    return min(options, key=lambda o: abs(o - val))


VOLTS = one_two_five(2e-3, 5)
TIMES = one_two_five(5e-9, 50)
PROBES = [1, 10, 20, 50, 100, 500, 1000]
COUPLING = ["DC", "AC", "GND"]
TRIG_SRC = ["CH1", "CH2"]
TRIG_SLOPE = ["RISe", "FALL"]
TRIG_MODE = ["AUTO", "NORMal"]
TRIG_COUP = ["DC", "AC", "HFRej", "LFRej", "NOISErej"]
ACQ_MODE = ["SAMple", "PEAKdetect", "AVErage"]
ACQ_AVG = [4, 16, 64, 128]
COLORS = {1: "#ffd23f", 2: "#3fd8ff"}


class Scope:
    """Full control of the TBS1000B-series scope. Usable with or without the GUI."""

    def __init__(self, resource):
        try:
            self.rm = pyvisa.ResourceManager()
            self.inst = self.rm.open_resource(resource)
        except Exception:
            self.rm = pyvisa.ResourceManager("@py")
            self.inst = self.rm.open_resource(resource)
        self.inst.timeout = 10000
        self.inst.write_termination = "\n"
        self.inst.read_termination = "\n"
        self.lock = threading.RLock()
        self.pre = {}
        self.count = {1: 0, 2: 0}
        self.cur_src = None
        self.xzero_ok = True
        try:
            self.inst.write("HEADer OFF")
        except Exception:
            pass
        self.idn = self.inst.query("*IDN?").strip()
        try:
            self.n = int(float(self.inst.query("HORizontal:RECOrdlength?")))
        except Exception:
            self.n = 2500
        for c in ("DATa:ENCdg RIBinary", "DATa:WIDth 1", "DATa:STARt 1",
                  f"DATa:STOP {self.n}"):
            self.inst.write(c)

    # ---- raw access
    def send(self, cmd):
        with self.lock:
            self.inst.write(cmd)
        self.pre.clear()
        self.cur_src = None

    write = send

    def query(self, cmd):
        with self.lock:
            r = self.inst.query(cmd).strip()
        self.cur_src = None
        return r

    # ---- vertical
    def set_channel(self, ch, on):
        self.send(f"SELect:CH{ch} {'ON' if on else 'OFF'}")

    def set_scale(self, ch, volts_per_div):
        self.send(f"CH{ch}:SCAle {float(volts_per_div):.3E}")

    def set_position(self, ch, divisions):
        self.send(f"CH{ch}:POSition {float(divisions):.3E}")

    def set_coupling(self, ch, mode):          # DC | AC | GND
        self.send(f"CH{ch}:COUPling {mode}")

    def set_probe(self, ch, factor):           # 1, 10, 20, 50, 100, 500, 1000
        self.send(f"CH{ch}:PRObe {float(factor):.3E}")

    def set_bandwidth(self, ch, on):
        self.send(f"CH{ch}:BANdwidth {'ON' if on else 'OFF'}")

    def set_invert(self, ch, on):
        self.send(f"CH{ch}:INVert {'ON' if on else 'OFF'}")

    # ---- horizontal
    def set_timebase(self, seconds_per_div):
        self.send(f"HORizontal:MAIn:SCAle {float(seconds_per_div):.3E}")

    def set_hposition(self, seconds):
        self.send(f"HORizontal:MAIn:POSition {float(seconds):.3E}")

    # ---- trigger
    def set_trigger(self, source=None, level=None, slope=None, mode=None, coupling=None):
        self.send("TRIGger:MAIn:TYPe EDGE")
        if source:
            self.send(f"TRIGger:MAIn:EDGE:SOUrce {source}")
        if slope:
            self.send(f"TRIGger:MAIn:EDGE:SLOpe {slope}")
        if coupling:
            self.send(f"TRIGger:MAIn:EDGE:COUPling {coupling}")
        if mode:
            self.send(f"TRIGger:MAIn:MODe {mode}")
        if level is not None:
            self.send(f"TRIGger:MAIn:LEVel {float(level):.4E}")

    def trigger_50(self):
        self.send("TRIGger:MAIn SETLevel")

    def force_trigger(self):
        self.send("TRIGger FORCe")

    # ---- acquisition
    def set_acquire(self, mode=None, averages=None):
        if mode:
            self.send(f"ACQuire:MODe {mode}")
        if averages:
            self.send(f"ACQuire:NUMAVg {int(averages)}")

    def run(self):
        self.send("ACQuire:STOPAfter RUNSTop")
        self.send("ACQuire:STATE RUN")

    def stop(self):
        self.send("ACQuire:STATE STOP")

    def single(self, timeout=8.0):
        """Arm a single sequence and wait until it completes."""
        self.send("ACQuire:STOPAfter SEQuence")
        self.send("ACQuire:STATE RUN")
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                if self.query("ACQuire:STATE?").strip().endswith("0"):
                    break
            except Exception:
                break
            time.sleep(0.05)

    def autoset(self):
        self.send("AUTOSet EXECute")

    # ---- read back current scope settings
    def read_settings(self):
        out = {}

        def q(key, cmd):
            try:
                out[key] = self.query(cmd)
            except Exception:
                pass
        for ch in (1, 2):
            q(f"scale{ch}", f"CH{ch}:SCAle?")
            q(f"pos{ch}", f"CH{ch}:POSition?")
            q(f"coupling{ch}", f"CH{ch}:COUPling?")
            q(f"probe{ch}", f"CH{ch}:PRObe?")
            q(f"bw{ch}", f"CH{ch}:BANdwidth?")
            q(f"invert{ch}", f"CH{ch}:INVert?")
        q("tdiv", "HORizontal:MAIn:SCAle?")
        q("hpos", "HORizontal:MAIn:POSition?")
        q("trig_level", "TRIGger:MAIn:LEVel?")
        q("trig_src", "TRIGger:MAIn:EDGE:SOUrce?")
        q("trig_slope", "TRIGger:MAIn:EDGE:SLOpe?")
        q("trig_mode", "TRIGger:MAIn:MODe?")
        q("trig_coup", "TRIGger:MAIn:EDGE:COUPling?")
        q("acq_mode", "ACQuire:MODe?")
        q("acq_avg", "ACQuire:NUMAVg?")
        return out

    # ---- waveform
    def read_channel(self, ch):
        """Returns (time_s, volts). Time is relative to the trigger point when the
        scope reports WFMPre:XZEro, otherwise centred on the record."""
        with self.lock:
            s = self.inst
            if self.cur_src != ch:
                s.write(f"DATa:SOUrce CH{ch}")
                self.cur_src = ch
            self.count[ch] += 1
            p = self.pre.get(ch)
            if p is None or self.count[ch] % 40 == 0:
                xzero = None
                if self.xzero_ok:
                    old = s.timeout
                    s.timeout = 1500
                    try:
                        xzero = float(s.query("WFMPre:XZEro?"))
                    except Exception:
                        self.xzero_ok = False
                        try:
                            s.clear()
                        except Exception:
                            pass
                    finally:
                        s.timeout = old
                p = (float(s.query("WFMPre:YMUlt?")), float(s.query("WFMPre:YZEro?")),
                     float(s.query("WFMPre:YOFf?")), float(s.query("WFMPre:XINcr?")), xzero)
                self.pre[ch] = p
            raw = s.query_binary_values("CURVe?", datatype="b", is_big_endian=False,
                                        container=np.array)
        ymult, yzero, yoff, xincr, xzero = p
        v = (raw.astype(np.float32) - yoff) * ymult + yzero
        if xzero is None:
            xzero = -len(v) / 2 * xincr
        t = xzero + np.arange(len(v)) * xincr
        return t, v

    def close(self):
        try:
            self.inst.close()
        except Exception:
            pass


def measure(t, v):
    vmax, vmin = float(v.max()), float(v.min())
    vpp = vmax - vmin
    res = {"Vpp": vpp, "Vrms": float(np.sqrt(np.mean(v ** 2))),
           "Mean": float(v.mean()), "Freq": None}
    if vpp > 1e-9 and len(v) > 20:
        vs = np.convolve(v, np.ones(5) / 5, mode="same")[2:-2]
        ts = t[2:-2]
        mid = (vs.max() + vs.min()) / 2
        above = vs > mid
        idx = np.where(~above[:-1] & above[1:])[0]
        if len(idx) >= 2:
            dv = vs[idx + 1] - vs[idx]
            tc = ts[idx] + (mid - vs[idx]) / np.where(dv == 0, 1e-12, dv) * (ts[idx + 1] - ts[idx])
            period = float(np.mean(np.diff(tc)))
            if period > 0:
                res["Freq"] = 1.0 / period
    return res


# ===================================================================== GUI
STYLE = """
QWidget { background: transparent; color: #e6e9f0;
          font-family: 'Segoe UI','Inter','Helvetica Neue',Arial; font-size: 13px; }
QMainWindow, #root { background: #0b0e14; }
QDialog, QMessageBox, QMenu { background: #131822; }
#header { background: #10141c; border-bottom: 1px solid #1d2331; }
#title { font-size: 15px; }
#card { background: #131822; border: 1px solid #1d2331; border-radius: 14px; }
#cardtitle { font-size: 11px; font-weight: 700; letter-spacing: 1.5px; color: #8b93a7; }
#rowlabel { color: #8b93a7; }
#chipcap { color: #7d869b; font-size: 10px; font-weight: 600; letter-spacing: 1px; }
#chipval { font-family: 'Cascadia Mono','Consolas','Menlo',monospace; font-size: 14px; font-weight: 600; }
#footer { color: #8b93a7; padding: 6px 16px; background: #10141c; border-top: 1px solid #1d2331; }
QPushButton { background: #1a2130; border: 1px solid #263046; border-radius: 9px;
              padding: 6px 12px; color: #e6e9f0; }
QPushButton:hover { background: #222b3f; border-color: #33405c; }
QPushButton:pressed { background: #2a3550; }
QPushButton:checked { background: #4f8cff; border-color: #4f8cff; color: white; }
QPushButton#primary { background: #4f8cff; border: none; color: white; font-weight: 600; }
QPushButton#primary:hover { background: #6a9fff; }
QPushButton#run { background: #1f3b2e; border: 1px solid #2d6a4c; color: #5cf0a8; font-weight: 600; }
QPushButton#run:hover { background: #26473a; }
QPushButton#stop { background: #3d2128; border: 1px solid #7a3340; color: #ff8795; font-weight: 600; }
QPushButton#stop:hover { background: #4a2830; }
QPushButton#step { padding: 4px 0; min-width: 30px; max-width: 30px; font-weight: 700; }
QPushButton#seg { border-radius: 8px; padding: 5px 10px; margin: 0 1px; }
QLabel#stepval { background: #0e121a; border: 1px solid #222a3b; border-radius: 9px;
                 padding: 5px 8px; font-weight: 600; }
QLineEdit, QComboBox { background: #0e121a; border: 1px solid #263046; border-radius: 9px;
                       padding: 6px 10px; selection-background-color: #4f8cff; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: #141a26; border: 1px solid #263046;
                              selection-background-color: #4f8cff; outline: 0; }
QPlainTextEdit { background: #0b0f16; border: 1px solid #1d2331; border-radius: 10px;
                 font-family: 'Cascadia Mono','Consolas',monospace; font-size: 12px; padding: 6px; }
QScrollArea { border: none; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical { background: #2a3247; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QToolTip { background: #1a2130; color: #e6e9f0; border: 1px solid #33405c; }
"""


def run_gui():
    try:
        import pyqtgraph as pg
        from pyqtgraph.Qt import QtWidgets as W, QtCore as C, QtGui as G
    except Exception:
        print("Installing PySide6 + pyqtgraph (one-time, may take a minute)...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyqtgraph", "PySide6"])
        import pyqtgraph as pg
        from pyqtgraph.Qt import QtWidgets as W, QtCore as C, QtGui as G
    Qt = C.Qt

    pg.setConfigOptions(antialias=True, background="#0b0e14", foreground="#8b93a7")

    def btn(text, name=None, checkable=False, tip=None):
        b = W.QPushButton(text)
        if name:
            b.setObjectName(name)
        b.setCheckable(checkable)
        b.setCursor(G.QCursor(Qt.CursorShape.PointingHandCursor))
        if tip:
            b.setToolTip(tip)
        return b

    class Card(W.QFrame):
        def __init__(self, title, color=None):
            super().__init__()
            self.setObjectName("card")
            self.lay = W.QVBoxLayout(self)
            self.lay.setContentsMargins(14, 12, 14, 14)
            self.lay.setSpacing(9)
            t = W.QLabel(title.upper())
            t.setObjectName("cardtitle")
            if color:
                t.setStyleSheet(f"color:{color};")
            self.lay.addWidget(t)

        def row(self, label, widget):
            h = W.QHBoxLayout()
            h.setSpacing(8)
            lb = W.QLabel(label)
            lb.setObjectName("rowlabel")
            lb.setFixedWidth(72)
            h.addWidget(lb)
            h.addWidget(widget, 1)
            self.lay.addLayout(h)

    class Chip(W.QWidget):
        def __init__(self, caption, color="#e6e9f0"):
            super().__init__()
            lay = W.QVBoxLayout(self)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(0)
            self.cap = W.QLabel(caption.upper())
            self.cap.setObjectName("chipcap")
            self.val = W.QLabel("\u2014")
            self.val.setObjectName("chipval")
            self.val.setStyleSheet(f"color:{color};")
            self.val.setMinimumWidth(92)
            lay.addWidget(self.cap)
            lay.addWidget(self.val)

        def set(self, text):
            self.val.setText(text)

    class Stepper(W.QWidget):
        """[<]  value  [>]  with a list of allowed values."""

        def __init__(self, items, labels, value, cb=None):
            super().__init__()
            self.items, self.labels, self.cb = items, labels, cb
            self.i = items.index(nearest(value, items))
            lay = W.QHBoxLayout(self)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(5)
            self.minus, self.plus = btn("\u25C0", "step"), btn("\u25B6", "step")
            self.lbl = W.QLabel()
            self.lbl.setObjectName("stepval")
            self.lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(self.minus)
            lay.addWidget(self.lbl, 1)
            lay.addWidget(self.plus)
            self.minus.clicked.connect(lambda checked=False: self._step(-1))
            self.plus.clicked.connect(lambda checked=False: self._step(1))
            self._show()

        def _show(self):
            self.lbl.setText(self.labels[self.i])

        def _step(self, d):
            j = max(0, min(len(self.items) - 1, self.i + d))
            if j != self.i:
                self.i = j
                self._show()
                if self.cb:
                    self.cb()

        def value(self):
            return self.items[self.i]

        def set_value(self, v):
            self.i = self.items.index(nearest(v, self.items))
            self._show()

    class Segmented(W.QWidget):
        def __init__(self, options, labels=None, value=None, cb=None):
            super().__init__()
            self.options, self.cb = options, cb
            labels = labels or options
            lay = W.QHBoxLayout(self)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(0)
            self.btns = []
            for k, text in enumerate(labels):
                b = btn(text, "seg", checkable=True)
                b.clicked.connect(lambda checked=False, k=k: self.set_index(k, True))
                lay.addWidget(b, 1)
                self.btns.append(b)
            self.i = 0
            self.set_value(value if value in options else options[0])

        def set_index(self, k, notify=False):
            self.i = k
            for j, b in enumerate(self.btns):
                b.setChecked(j == k)
            if notify and self.cb:
                self.cb()

        def value(self):
            return self.options[self.i]

        def set_value(self, v):
            u = str(v).upper()
            for k, o in enumerate(self.options):
                if o.upper() == u or o.upper().startswith(u) or u.startswith(o.upper()):
                    self.set_index(k)
                    return

    class Nudge(W.QWidget):
        """[minus] value [plus] [reset] - hold to repeat."""

        def __init__(self, minus, plus, on_nudge, on_reset=None, reset_text="\u27F2", reset_tip="Reset"):
            super().__init__()
            lay = W.QHBoxLayout(self)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(5)
            self.m, self.p = btn(minus, "step"), btn(plus, "step")
            for b, s in ((self.m, -1), (self.p, 1)):
                b.setAutoRepeat(True)
                b.setAutoRepeatDelay(380)
                b.setAutoRepeatInterval(70)
                b.clicked.connect(lambda checked=False, s=s: on_nudge(s))
            self.lbl = W.QLabel("0")
            self.lbl.setObjectName("stepval")
            self.lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(self.m)
            lay.addWidget(self.lbl, 1)
            lay.addWidget(self.p)
            if on_reset:
                r = btn(reset_text, "step", tip=reset_tip)
                r.clicked.connect(lambda checked=False: on_reset())
                lay.addWidget(r)

        def set_text(self, t):
            self.lbl.setText(t)

    class Win(W.QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("TBS1072B-EDU \u00b7 Virtual Oscilloscope")
            self.resize(1500, 900)
            self.scope = None
            self.demo = False
            self.running = False
            self.single_req = False
            self.pause_until = 0
            self.alive = True
            self.latest = None
            self.error = None
            self.data = {1: None, 2: None}
            self.cmdq = queue.Queue()
            self.results = queue.Queue()
            cfg = CONFIG
            self.enabled = {c: cfg["ch"][c]["on"] for c in (1, 2)}
            self.scales = {c: nearest(cfg["ch"][c]["vdiv"], VOLTS) for c in (1, 2)}
            self.pos = {c: float(cfg["ch"][c]["pos"]) for c in (1, 2)}
            self.tscale = nearest(cfg["tdiv"], TIMES)
            self.hpos = float(cfg["hpos"])
            self.trig_level = float(cfg["trigger"]["level"])
            self._xkey = None
            self._frame = 0
            self.xs = (-5 * self.tscale, 5 * self.tscale)
            self._build()
            self._set_ticks()
            self.set_status("Disconnected", "off")
            self.timer = C.QTimer(self)
            self.timer.timeout.connect(self.tick)
            self.timer.start(20)
            threading.Thread(target=self.worker, daemon=True).start()
            C.QTimer.singleShot(200, self.refresh_resources)

        # ============================================================ build
        def _build(self):
            root = W.QWidget()
            root.setObjectName("root")
            self.setCentralWidget(root)
            outer = W.QVBoxLayout(root)
            outer.setContentsMargins(0, 0, 0, 0)
            outer.setSpacing(0)
            outer.addWidget(self._build_header())
            body = W.QHBoxLayout()
            body.setContentsMargins(12, 12, 12, 8)
            body.setSpacing(12)
            body.addWidget(self._build_sidebar())
            body.addLayout(self._build_main(), 1)
            outer.addLayout(body, 1)
            self.foot = W.QLabel("Ready")
            self.foot.setObjectName("footer")
            outer.addWidget(self.foot)

        def _build_header(self):
            hdr = W.QFrame()
            hdr.setObjectName("header")
            h = W.QHBoxLayout(hdr)
            h.setContentsMargins(16, 10, 16, 10)
            h.setSpacing(8)
            title = W.QLabel("<b>TBS1072B-EDU</b>  <span style='color:#8b93a7'>Virtual Oscilloscope</span>")
            title.setObjectName("title")
            h.addWidget(title)
            h.addSpacing(14)
            self.res_cb = W.QComboBox()
            self.res_cb.setEditable(True)
            self.res_cb.setMinimumWidth(340)
            h.addWidget(self.res_cb)
            b = btn("Refresh")
            b.clicked.connect(lambda checked=False: self.refresh_resources())
            h.addWidget(b)
            b = btn("Connect", "primary")
            b.clicked.connect(lambda checked=False: self.connect())
            h.addWidget(b)
            b = btn("Demo")
            b.clicked.connect(lambda checked=False: self.start_demo())
            h.addWidget(b)
            self.status = W.QLabel()
            h.addWidget(self.status)
            h.addStretch(1)
            self.btn_run = btn("\u25B6  Run", "run")
            self.btn_run.clicked.connect(lambda checked=False: self.toggle_run())
            h.addWidget(self.btn_run)
            b = btn("Single")
            b.clicked.connect(lambda checked=False: self.single())
            h.addWidget(b)
            b = btn("Autoset")
            b.clicked.connect(lambda checked=False: self.autoset())
            h.addWidget(b)
            self.btn_scpi = btn("SCPI", checkable=True, tip="Show SCPI console")
            self.btn_scpi.toggled.connect(lambda on: self.console.setVisible(on))
            h.addWidget(self.btn_scpi)
            return hdr

        def _build_sidebar(self):
            scroll = W.QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFixedWidth(352)
            scroll.setFrameShape(W.QFrame.Shape.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            inner = W.QWidget()
            lay = W.QVBoxLayout(inner)
            lay.setContentsMargins(0, 0, 8, 0)
            lay.setSpacing(12)
            scroll.setWidget(inner)
            self.ui = {}
            for ch in (1, 2):
                c = CONFIG["ch"][ch]
                card = Card(f"Channel {ch}", COLORS[ch])
                u = {}
                u["on"] = btn("ON" if self.enabled[ch] else "OFF", checkable=True)
                u["on"].setChecked(self.enabled[ch])
                u["on"].toggled.connect(lambda on, ch=ch: self.on_ch_on(ch, on))
                card.row("Channel", u["on"])
                u["vdiv"] = Stepper(VOLTS, [eng(v, "V") for v in VOLTS], c["vdiv"],
                                    lambda ch=ch: self.on_vdiv(ch))
                card.row("Volts/div", u["vdiv"])
                u["pos"] = Nudge("\u25BC", "\u25B2", lambda s, ch=ch: self.nudge_pos(ch, s),
                                 lambda ch=ch: self.reset_pos(ch), "0", "Centre trace")
                u["pos"].set_text(f"{self.pos[ch]:+.2f} div")
                card.row("Position", u["pos"])
                u["coup"] = Segmented(COUPLING, value=c["coupling"], cb=lambda ch=ch: self.on_coup(ch))
                card.row("Coupling", u["coup"])
                u["probe"] = Stepper(PROBES, [f"{p}\u00d7" for p in PROBES], c["probe"],
                                     lambda ch=ch: self.on_probe(ch))
                card.row("Probe", u["probe"])
                fr = W.QHBoxLayout()
                u["bw"] = btn("BW 20 MHz", checkable=True)
                u["bw"].setChecked(c["bw"])
                u["bw"].toggled.connect(lambda on, ch=ch: self._dev(lambda s: s.set_bandwidth(ch, on)))
                u["inv"] = btn("Invert", checkable=True)
                u["inv"].setChecked(c["invert"])
                u["inv"].toggled.connect(lambda on, ch=ch: self._dev(lambda s: s.set_invert(ch, on)))
                fr.addWidget(u["bw"])
                fr.addWidget(u["inv"])
                card.lay.addLayout(fr)
                self.ui[ch] = u
                lay.addWidget(card)

            card = Card("Horizontal")
            self.t_step = Stepper(TIMES, [eng(v, "s") for v in TIMES], CONFIG["tdiv"], self.on_tdiv)
            card.row("Time/div", self.t_step)
            self.h_nudge = Nudge("\u25C0", "\u25B6", self.nudge_hpos, self.reset_hpos, "0", "Reset position")
            self.h_nudge.set_text(eng(self.hpos, "s"))
            card.row("Position", self.h_nudge)
            lay.addWidget(card)

            tg = CONFIG["trigger"]
            card = Card("Trigger")
            self.trig_src = Segmented(TRIG_SRC, value=tg["source"], cb=self.apply_trigger)
            card.row("Source", self.trig_src)
            self.trig_slope = Segmented(TRIG_SLOPE, ["Rising", "Falling"], tg["slope"], self.apply_trigger)
            card.row("Slope", self.trig_slope)
            self.trig_mode = Segmented(TRIG_MODE, ["Auto", "Normal"], tg["mode"], self.apply_trigger)
            card.row("Mode", self.trig_mode)
            self.trig_coup = W.QComboBox()
            self.trig_coup.addItems(TRIG_COUP)
            self.trig_coup.setCurrentText(tg["coupling"])
            self.trig_coup.currentTextChanged.connect(lambda t: self.apply_trigger())
            card.row("Coupling", self.trig_coup)
            self.l_nudge = Nudge("\u25BC", "\u25B2", self.nudge_level, self.set_50, "50%", "Set level to 50%")
            self.l_nudge.set_text(eng(self.trig_level, "V"))
            card.row("Level", self.l_nudge)
            b = btn("Force trigger")
            b.clicked.connect(lambda checked=False: self._dev(lambda s: s.force_trigger()))
            card.lay.addWidget(b)
            lay.addWidget(card)

            card = Card("Acquire")
            self.acq_mode = Segmented(ACQ_MODE, ["Sample", "Peak", "Average"],
                                      CONFIG["acquire"]["mode"], self.apply_acquire)
            card.row("Mode", self.acq_mode)
            self.acq_avg = Stepper(ACQ_AVG, [str(a) for a in ACQ_AVG], CONFIG["acquire"]["avg"],
                                   self.apply_acquire)
            card.row("Averages", self.acq_avg)
            r = W.QHBoxLayout()
            b1 = btn("Push all")
            b1.clicked.connect(lambda checked=False: self.push_all())
            b2 = btn("Read from scope")
            b2.clicked.connect(lambda checked=False: self.read_from_scope())
            r.addWidget(b1)
            r.addWidget(b2)
            card.lay.addLayout(r)
            r = W.QHBoxLayout()
            b3 = btn("Save CSV")
            b3.clicked.connect(lambda checked=False: self.save_csv())
            b4 = btn("Save PNG")
            b4.clicked.connect(lambda checked=False: self.save_png())
            r.addWidget(b3)
            r.addWidget(b4)
            card.lay.addLayout(r)
            lay.addWidget(card)
            lay.addStretch(1)
            return scroll

        def _build_main(self):
            col = W.QVBoxLayout()
            col.setSpacing(12)
            col.addWidget(self._build_plot(), 1)
            bottom = W.QHBoxLayout()
            bottom.setSpacing(12)
            bottom.addWidget(self._build_meas_card())
            bottom.addWidget(self._build_cursor_card(), 1)
            col.addLayout(bottom)
            # SCPI console
            self.console = W.QFrame()
            self.console.setObjectName("card")
            cl = W.QVBoxLayout(self.console)
            cl.setContentsMargins(12, 10, 12, 12)
            self.cmd_edit = W.QLineEdit()
            self.cmd_edit.setPlaceholderText("SCPI command, e.g.  CH1:SCAle 0.5   or   *IDN?   (Enter to send)")
            self.cmd_edit.returnPressed.connect(self.send_console)
            self.log = W.QPlainTextEdit()
            self.log.setReadOnly(True)
            self.log.setMaximumHeight(120)
            cl.addWidget(self.cmd_edit)
            cl.addWidget(self.log)
            self.console.setVisible(False)
            col.addWidget(self.console)
            return col

        def _build_plot(self):
            self.plot = pg.PlotWidget()
            pi = self.plot.getPlotItem()
            self.pi = pi
            pi.showGrid(x=True, y=True, alpha=0.28)
            pi.setMouseEnabled(False, False)
            pi.setMenuEnabled(False)
            pi.hideButtons()
            pi.disableAutoRange()
            pi.setYRange(-4, 4, padding=0)
            pi.setXRange(self.xs[0], self.xs[1], padding=0)
            pi.setLabel("bottom", "Time", units="s")
            la = pi.getAxis("left")
            la.setStyle(showValues=False)
            la.setWidth(10)
            la.setTickSpacing(1, 0.5)
            self.curves = {}
            self.gmark = {}
            for ch in (1, 2):
                self.curves[ch] = pi.plot(pen=pg.mkPen(COLORS[ch], width=1.7))
                self.curves[ch].setZValue(10)
                m = pg.TextItem(str(ch), color="#000000", fill=pg.mkBrush(COLORS[ch]), anchor=(0, 0.5))
                m.setZValue(12)
                pi.addItem(m, ignoreBounds=True)
                self.gmark[ch] = m
            dash = Qt.PenStyle.DashLine
            orange = "#ff9f43"
            self.trig_line = pg.InfiniteLine(angle=0, pen=pg.mkPen(orange, width=1, style=dash))
            self.trig_pos = pg.InfiniteLine(pos=0, angle=90,
                                            pen=pg.mkPen(orange, width=1, style=Qt.PenStyle.DotLine))
            self.trig_tag = pg.TextItem("T", color="#000000", fill=pg.mkBrush(orange), anchor=(1, 0.5))
            for it in (self.trig_line, self.trig_pos, self.trig_tag):
                it.setZValue(8)
                pi.addItem(it, ignoreBounds=True)

            # ---- cursors
            blue = "#4f8cff"
            self.cur_t = pg.LinearRegionItem(values=(-2 * self.tscale, 2 * self.tscale),
                                             orientation="vertical", brush=pg.mkBrush(79, 140, 255, 36))
            for ln in self.cur_t.lines:
                ln.setPen(pg.mkPen(blue, width=1.6))
                ln.setHoverPen(pg.mkPen("#9dbdff", width=3))
            self.cur_v1 = pg.InfiniteLine(pos=1.5, angle=0, movable=True, bounds=(-4, 4),
                                          pen=pg.mkPen(orange, width=1.4, style=dash),
                                          hoverPen=pg.mkPen("#ffc58a", width=3))
            self.cur_v2 = pg.InfiniteLine(pos=-1.5, angle=0, movable=True, bounds=(-4, 4),
                                          pen=pg.mkPen(orange, width=1.4, style=dash),
                                          hoverPen=pg.mkPen("#ffc58a", width=3))
            self.cur_lbl = {
                "T1": pg.TextItem("T1", color="#9dbdff", anchor=(1, 0)),
                "T2": pg.TextItem("T2", color="#9dbdff", anchor=(0, 0)),
                "V1": pg.TextItem("V1", color="#ffc58a", anchor=(1, 1)),
                "V2": pg.TextItem("V2", color="#ffc58a", anchor=(1, 1)),
            }
            self.cursor_items = [self.cur_t, self.cur_v1, self.cur_v2] + list(self.cur_lbl.values())
            for it in self.cursor_items:
                it.setZValue(20)
                pi.addItem(it, ignoreBounds=True)
                it.setVisible(False)
            self.cur_t.sigRegionChanged.connect(self.update_cursors)
            self.cur_v1.sigPositionChanged.connect(self.update_cursors)
            self.cur_v2.sigPositionChanged.connect(self.update_cursors)
            frame = W.QFrame()
            frame.setObjectName("card")
            fl = W.QVBoxLayout(frame)
            fl.setContentsMargins(6, 6, 6, 6)
            fl.addWidget(self.plot)
            return frame

        def _build_meas_card(self):
            card = Card("Measurements")
            g = W.QGridLayout()
            g.setHorizontalSpacing(16)
            g.setVerticalSpacing(8)
            self.mchips = {}
            for r, ch in enumerate((1, 2)):
                lb = W.QLabel(f"CH{ch}")
                lb.setStyleSheet(f"color:{COLORS[ch]}; font-weight:700;")
                g.addWidget(lb, r, 0)
                self.mchips[ch] = {}
                for k, name in enumerate(("Vpp", "Vrms", "Mean", "Freq")):
                    chip = Chip(name, COLORS[ch])
                    self.mchips[ch][name] = chip
                    g.addWidget(chip, r, k + 1)
            card.lay.addLayout(g)
            return card

        def _build_cursor_card(self):
            card = Card("Cursors")
            top = W.QHBoxLayout()
            self.cur_btn = btn("Cursors", checkable=True, tip="Show / hide cursors")
            self.cur_btn.toggled.connect(self.on_cursors_toggle)
            self.cur_src = Segmented(["1", "2"], ["CH1", "CH2"], "1", self.update_cursors)
            b1 = btn("Find burst", "primary", tip="Snap T1/T2 onto the burst and show its width")
            b1.clicked.connect(lambda checked=False: self.find_burst())
            b2 = btn("Reset")
            b2.clicked.connect(lambda checked=False: self.reset_cursors())
            top.addWidget(self.cur_btn)
            top.addWidget(self.cur_src)
            top.addWidget(b1)
            top.addWidget(b2)
            top.addStretch(1)
            card.lay.addLayout(top)
            g = W.QGridLayout()
            g.setHorizontalSpacing(16)
            g.setVerticalSpacing(6)
            blue, orange = "#9dbdff", "#ffc58a"
            self.cchips = {
                "dT": Chip("\u0394T  (width)", "#4f8cff"), "invdT": Chip("1/\u0394T", blue),
                "T1": Chip("T1", blue), "T2": Chip("T2", blue),
                "dV": Chip("\u0394V", orange), "V1": Chip("V1", orange), "V2": Chip("V2", orange),
                "VT1": Chip("V @ T1", "#e6e9f0"), "VT2": Chip("V @ T2", "#e6e9f0"),
            }
            order = [["dT", "invdT", "T1", "T2"], ["dV", "V1", "V2", "VT1", "VT2"]]
            for r, names in enumerate(order):
                for c, n in enumerate(names):
                    g.addWidget(self.cchips[n], r, c)
            card.lay.addLayout(g)
            return card

        # ============================================================ helpers
        def note(self, text):
            self.foot.setText(text)

        def set_status(self, text, kind):
            col, bg = {"ok": ("#3ddc97", "rgba(61,220,151,0.13)"),
                       "demo": ("#ffb84d", "rgba(255,184,77,0.13)"),
                       "off": ("#8b93a7", "rgba(139,147,167,0.13)"),
                       "err": ("#ff5c6c", "rgba(255,92,108,0.13)"),
                       "busy": ("#4f8cff", "rgba(79,140,255,0.13)")}[kind]
            self.status.setText(f"\u25CF  {text}")
            self.status.setStyleSheet(f"color:{col}; background:{bg}; border-radius:11px; padding:4px 12px;")

        def set_running(self, on):
            self.running = on
            self.btn_run.setText("\u25A0  Stop" if on else "\u25B6  Run")
            self.btn_run.setObjectName("stop" if on else "run")
            self.btn_run.style().unpolish(self.btn_run)
            self.btn_run.style().polish(self.btn_run)

        def _set_ticks(self):
            self.pi.getAxis("bottom").setTickSpacing(self.tscale, self.tscale / 5)

        def _dev(self, fn, done=None):
            """Run fn(scope) on the worker thread; done(result, error) runs in the UI thread."""
            self.cmdq.put((fn, done))

        # ============================================================ connection
        def refresh_resources(self):
            def job():
                found = []
                for backend in ("", "@py"):
                    try:
                        rm = pyvisa.ResourceManager(backend) if backend else pyvisa.ResourceManager()
                        for r in rm.list_resources():
                            if r not in found:
                                found.append(r)
                    except Exception:
                        pass
                self.results.put((self._res_found, found, None))
            self.note("Searching for instruments...")
            threading.Thread(target=job, daemon=True).start()

        def _res_found(self, found, err):
            cur = self.res_cb.currentText().strip()
            self.res_cb.clear()
            self.res_cb.addItems(found)
            if CONFIG["resource"]:
                self.res_cb.setCurrentText(CONFIG["resource"])
            elif cur:
                self.res_cb.setCurrentText(cur)
            self.note(f"{len(found)} instrument(s) found. You can also type e.g. TCPIP0::192.168.1.50::INSTR")
            if CONFIG["auto_connect"] and CONFIG["resource"] and self.scope is None and not self.demo:
                CONFIG["auto_connect"] = False
                self.connect()

        def _drop_scope(self):
            old, self.scope = self.scope, None
            self.set_running(False)
            self.pause_until = time.time() + 0.6
            if old:
                threading.Thread(target=lambda: (time.sleep(0.5), old.close()), daemon=True).start()

        def connect(self):
            res = self.res_cb.currentText().strip()
            if not res:
                W.QMessageBox.warning(self, "Connect", "No VISA resource selected.")
                return
            self._drop_scope()
            self.demo = False
            self.set_status("Connecting\u2026", "busy")

            def job():
                try:
                    sc, err = Scope(res), None
                except Exception as e:
                    sc, err = None, str(e)
                self.results.put((self._connected, sc, err))
            threading.Thread(target=job, daemon=True).start()

        def _connected(self, sc, err):
            if err:
                self.set_status("Disconnected", "off")
                W.QMessageBox.critical(self, "Connection failed", err)
                return
            self.scope = sc
            self.set_status(f"Connected \u00b7 {sc.idn}", "ok")
            self.push_all()
            self._dev(lambda s: s.run())
            self.set_running(True)

        def start_demo(self):
            self._drop_scope()
            self.demo = True
            self.set_running(True)
            self.set_status("Demo mode (simulated)", "demo")
            self.note("Demo: CH1 sine, CH2 gated burst - try Cursors > Find burst.")

        # ============================================================ settings
        def on_ch_on(self, ch, on):
            self.enabled[ch] = on
            self.ui[ch]["on"].setText("ON" if on else "OFF")
            self._dev(lambda s: s.set_channel(ch, on))

        def on_vdiv(self, ch):
            v = self.ui[ch]["vdiv"].value()
            self.scales[ch] = v
            self._dev(lambda s: s.set_scale(ch, v))

        def on_coup(self, ch):
            v = self.ui[ch]["coup"].value()
            self._dev(lambda s: s.set_coupling(ch, v))

        def on_probe(self, ch):
            v = self.ui[ch]["probe"].value()
            self._dev(lambda s: s.set_probe(ch, v))

        def nudge_pos(self, ch, sign):
            self.pos[ch] = round(max(-6.0, min(6.0, self.pos[ch] + sign * 0.2)), 3)
            self._push_pos(ch)

        def reset_pos(self, ch):
            self.pos[ch] = 0.0
            self._push_pos(ch)

        def _push_pos(self, ch):
            p = self.pos[ch]
            self.ui[ch]["pos"].set_text(f"{p:+.2f} div")
            self._dev(lambda s: s.set_position(ch, p))

        def on_tdiv(self):
            self.tscale = self.t_step.value()
            self._set_ticks()
            self._xkey = None
            t = self.tscale
            self._dev(lambda s: s.set_timebase(t))

        def nudge_hpos(self, sign):
            self.hpos += sign * self.tscale * 0.2
            self._push_hpos()

        def reset_hpos(self):
            self.hpos = 0.0
            self._push_hpos()

        def _push_hpos(self):
            h = self.hpos
            self.h_nudge.set_text(eng(h, "s"))
            self._dev(lambda s: s.set_hposition(h))

        def _trig_ch(self):
            return int(self.trig_src.value()[-1])

        def nudge_level(self, sign):
            self.trig_level += sign * 0.2 * self.scales[self._trig_ch()]
            self.l_nudge.set_text(eng(self.trig_level, "V"))
            lv = self.trig_level
            self._dev(lambda s: s.set_trigger(level=lv))

        def set_50(self):
            def fn(s):
                s.trigger_50()
                return s.query("TRIGger:MAIn:LEVel?")

            def done(res, err):
                try:
                    self.trig_level = float(str(res).split()[-1])
                    self.l_nudge.set_text(eng(self.trig_level, "V"))
                except Exception:
                    pass
            self._dev(fn, done)

        def apply_trigger(self):
            a = (self.trig_src.value(), self.trig_level, self.trig_slope.value(),
                 self.trig_mode.value(), self.trig_coup.currentText())
            self._dev(lambda s: s.set_trigger(*a))

        def apply_acquire(self):
            m, n = self.acq_mode.value(), self.acq_avg.value()
            self._dev(lambda s: s.set_acquire(m, n))

        def push_all(self):
            snap = {c: dict(coup=self.ui[c]["coup"].value(), probe=self.ui[c]["probe"].value(),
                            bw=self.ui[c]["bw"].isChecked(), inv=self.ui[c]["inv"].isChecked(),
                            vdiv=self.scales[c], pos=self.pos[c], on=self.enabled[c]) for c in (1, 2)}
            tdiv, hpos = self.tscale, self.hpos
            trig = (self.trig_src.value(), self.trig_level, self.trig_slope.value(),
                    self.trig_mode.value(), self.trig_coup.currentText())
            acq = (self.acq_mode.value(), self.acq_avg.value())

            def fn(s):
                for c in (1, 2):
                    d = snap[c]
                    s.set_coupling(c, d["coup"])
                    s.set_probe(c, d["probe"])
                    s.set_bandwidth(c, d["bw"])
                    s.set_invert(c, d["inv"])
                    s.set_scale(c, d["vdiv"])
                    s.set_position(c, d["pos"])
                    s.set_channel(c, d["on"])
                s.set_timebase(tdiv)
                s.set_hposition(hpos)
                s.set_trigger(*trig)
                s.set_acquire(*acq)
            self._dev(fn, lambda r, e: self.note(f"Error pushing settings: {e}" if e else "All settings sent to scope."))

        def read_from_scope(self):
            if not self.scope:
                self.note("Connect to a scope first.")
                return
            self._dev(lambda s: s.read_settings(), self._apply_settings)

        def _apply_settings(self, d, err):
            if err or not d:
                self.note(f"Could not read settings: {err}")
                return

            def num(key):
                try:
                    return float(d[key].split()[-1])
                except Exception:
                    return None

            def onoff(key):
                return d.get(key, "").strip().upper() in ("1", "ON")
            for ch in (1, 2):
                u = self.ui[ch]
                s = num(f"scale{ch}")
                if s:
                    u["vdiv"].set_value(s)
                    self.scales[ch] = u["vdiv"].value()
                p = num(f"pos{ch}")
                if p is not None:
                    self.pos[ch] = p
                    u["pos"].set_text(f"{p:+.2f} div")
                if d.get(f"coupling{ch}"):
                    u["coup"].set_value(d[f"coupling{ch}"])
                pr = num(f"probe{ch}")
                if pr:
                    u["probe"].set_value(pr)
                u["bw"].blockSignals(True)
                u["bw"].setChecked(onoff(f"bw{ch}"))
                u["bw"].blockSignals(False)
                u["inv"].blockSignals(True)
                u["inv"].setChecked(onoff(f"invert{ch}"))
                u["inv"].blockSignals(False)
            t = num("tdiv")
            if t:
                self.t_step.set_value(t)
                self.tscale = self.t_step.value()
                self._set_ticks()
                self._xkey = None
            h = num("hpos")
            if h is not None:
                self.hpos = h
                self.h_nudge.set_text(eng(h, "s"))
            lv = num("trig_level")
            if lv is not None:
                self.trig_level = lv
                self.l_nudge.set_text(eng(lv, "V"))
            for key, w in (("trig_src", self.trig_src), ("trig_slope", self.trig_slope),
                           ("trig_mode", self.trig_mode), ("acq_mode", self.acq_mode)):
                if d.get(key):
                    w.set_value(d[key])
            if d.get("trig_coup"):
                for o in TRIG_COUP:
                    if o.upper().startswith(d["trig_coup"].strip().upper()[:3]):
                        self.trig_coup.blockSignals(True)
                        self.trig_coup.setCurrentText(o)
                        self.trig_coup.blockSignals(False)
                        break
            a = num("acq_avg")
            if a:
                self.acq_avg.set_value(a)
            self.note("Panel updated from scope settings.")

        def send_console(self):
            cmd = self.cmd_edit.text().strip()
            if not cmd:
                return
            self.cmd_edit.clear()
            self.log.appendPlainText(f">> {cmd}")
            if not self.scope:
                self.log.appendPlainText("   (not connected)")
                return

            def fn(s):
                return s.query(cmd) if cmd.endswith("?") else (s.send(cmd), None)[1]

            def done(res, err):
                if err:
                    self.log.appendPlainText(f"!! {err}")
                elif res is not None:
                    self.log.appendPlainText(f"<< {res}")
            self._dev(fn, done)

        # ============================================================ run control
        def toggle_run(self):
            new = not self.running
            self.set_running(new)
            if self.scope:
                self._dev(lambda s: s.run() if new else s.stop())

        def single(self):
            self.set_running(False)
            self.single_req = True

        def autoset(self):
            if not self.scope:
                self.note("Autoset needs a connected scope.")
                return
            self.pause_until = time.time() + 3.5
            self._dev(lambda s: s.autoset())
            self.note("Autoset running...")
            C.QTimer.singleShot(3800, self.read_from_scope)

        # ============================================================ worker thread
        def _demo_data(self, ch):
            n, td = 2500, self.tscale
            t = np.linspace(-5, 5, n) * td - self.hpos
            sc = self.scales[ch]
            if ch == 1:
                v = 2.0 * sc * np.sin(2 * np.pi * (1.0 / (td * 2.5)) * t + self._phase)
            else:
                gate = ((t > -2.0 * td) & (t < 1.5 * td)).astype(float)
                v = 1.5 * sc * np.sin(2 * np.pi * (3.0 / td) * t) * gate
            return t, (v + np.random.normal(0, 0.012 * sc, n)).astype(np.float32)

        def _drain(self):
            while True:
                try:
                    fn, done = self.cmdq.get_nowait()
                except queue.Empty:
                    return
                sc = self.scope
                if sc is None:
                    if done:
                        self.results.put((done, None, "not connected"))
                    continue
                try:
                    res, err = fn(sc), None
                except Exception as e:
                    res, err = None, str(e)
                if done:
                    self.results.put((done, res, err))

        def worker(self):
            self._phase = 0.0
            while self.alive:
                self._drain()
                if time.time() < self.pause_until or not (self.scope or self.demo) \
                        or not (self.running or self.single_req):
                    time.sleep(0.02)
                    continue
                try:
                    sc = self.scope
                    if self.single_req and sc:
                        sc.single()
                    new = {}
                    for ch in (1, 2):
                        if not self.enabled[ch]:
                            new[ch] = None
                        elif self.demo:
                            new[ch] = self._demo_data(ch)
                        elif sc is not None:
                            new[ch] = sc.read_channel(ch)
                    self._phase += 0.25
                    self.latest = new
                    if self.demo:
                        time.sleep(0.03)
                except Exception as e:
                    if self.scope is not None:
                        self.error = str(e)
                        self.running = False
                self.single_req = False

        # ============================================================ UI tick / draw
        def tick(self):
            while True:
                try:
                    done, res, err = self.results.get_nowait()
                except queue.Empty:
                    break
                try:
                    done(res, err)
                except Exception as e:
                    self.note(f"UI error: {e}")
            if self.error:
                self.note(f"Acquire error: {self.error}")
                self.set_status("Error", "err")
                self.error = None
                self.set_running(False)
            d, self.latest = self.latest, None
            if d is not None:
                self.data = d
                self.draw()

        def draw(self):
            self._frame += 1
            show = self._frame % 8 == 0
            xs = None
            for ch in (1, 2):
                d = self.data[ch]
                cv = self.curves[ch]
                if d is None:
                    cv.setVisible(False)
                    self.gmark[ch].setVisible(False)
                    if show:
                        for chip in self.mchips[ch].values():
                            chip.set("off")
                    continue
                t, v = d
                cv.setVisible(True)
                cv.setData(t, v / self.scales[ch] + self.pos[ch])
                self.gmark[ch].setVisible(True)
                xs = (float(t[0]), float(t[-1]))
                if show:
                    m = measure(t, v)
                    chips = self.mchips[ch]
                    chips["Vpp"].set(eng(m["Vpp"], "V"))
                    chips["Vrms"].set(eng(m["Vrms"], "V"))
                    chips["Mean"].set(eng(m["Mean"], "V"))
                    chips["Freq"].set(eng(m["Freq"], "Hz") if m["Freq"] else "---")
            if xs:
                self.xs = xs
                key = (round(xs[0], 15), round(xs[1], 15))
                if key != self._xkey:
                    self._xkey = key
                    self.pi.setXRange(xs[0], xs[1], padding=0)
            for ch in (1, 2):
                self.gmark[ch].setPos(self.xs[0], self.pos[ch])
            tc = self._trig_ch()
            y = self.trig_level / self.scales[tc] + self.pos[tc]
            self.trig_line.setPos(y)
            self.trig_tag.setPos(self.xs[1], y)
            if self.cur_btn.isChecked() and show:
                self.update_cursors()

        # ============================================================ cursors
        def _cur_ch(self):
            return int(self.cur_src.value())

        def on_cursors_toggle(self, on):
            for it in self.cursor_items:
                it.setVisible(on)
            if on:
                t1, t2 = sorted(self.cur_t.getRegion())
                if t2 < self.xs[0] or t1 > self.xs[1]:
                    self.reset_cursors()
                self.update_cursors()

        def reset_cursors(self):
            cx = (self.xs[0] + self.xs[1]) / 2
            self.cur_t.setRegion((cx - 2 * self.tscale, cx + 2 * self.tscale))
            self.cur_v1.setValue(1.5)
            self.cur_v2.setValue(-1.5)
            self.update_cursors()

        def find_burst(self):
            ch = self._cur_ch()
            d = self.data[ch]
            if d is None:
                self.note(f"No CH{ch} data yet - press Run (or Demo) first.")
                return
            t, v = d
            n = len(v)
            k = max(5, n // 25)
            base = float(np.median(np.concatenate((v[:k], v[-k:]))))
            x = np.abs(v - base)
            pk = float(x.max())
            if pk < 1e-9:
                self.note("Flat signal - no burst found.")
                return
            idx = np.where(x > 0.3 * pk)[0]
            s, e = int(idx[0]), int(idx[-1])
            if e <= s:
                self.note("Burst too short to measure.")
                return
            self.cur_btn.setChecked(True)
            self.cur_t.setRegion((float(t[s]), float(t[e])))
            self.update_cursors()
            self.note(f"CH{ch} burst width: {eng(float(t[e] - t[s]), 's')}  "
                      f"(from {eng(float(t[s]), 's')} to {eng(float(t[e]), 's')}).  Drag T1/T2 to fine-tune.")

        def update_cursors(self):
            ch = self._cur_ch()
            t1, t2 = sorted(self.cur_t.getRegion())
            y1, y2 = self.cur_v1.value(), self.cur_v2.value()
            dt = t2 - t1
            vd, pos = self.scales[ch], self.pos[ch]
            v1, v2 = (y1 - pos) * vd, (y2 - pos) * vd
            c = self.cchips
            c["dT"].set(eng(dt, "s"))
            c["invdT"].set(eng(1.0 / dt, "Hz") if dt > 0 else "---")
            c["T1"].set(eng(t1, "s"))
            c["T2"].set(eng(t2, "s"))
            c["dV"].set(eng(abs(v1 - v2), "V"))
            c["V1"].set(eng(v1, "V"))
            c["V2"].set(eng(v2, "V"))
            d = self.data[ch]
            if d is not None and len(d[0]) > 1:
                c["VT1"].set(eng(float(np.interp(t1, d[0], d[1])), "V"))
                c["VT2"].set(eng(float(np.interp(t2, d[0], d[1])), "V"))
            else:
                c["VT1"].set("---")
                c["VT2"].set("---")
            self.cur_lbl["T1"].setPos(t1, 3.9)
            self.cur_lbl["T2"].setPos(t2, 3.9)
            self.cur_lbl["T1"].setText(f"T1 {eng(t1, 's')}")
            self.cur_lbl["T2"].setText(f"T2 {eng(t2, 's')}")
            self.cur_lbl["V1"].setPos(self.xs[1], y1)
            self.cur_lbl["V2"].setPos(self.xs[1], y2)
            self.cur_lbl["V1"].setText(f"V1 {eng(v1, 'V')}")
            self.cur_lbl["V2"].setText(f"V2 {eng(v2, 'V')}")

        # ============================================================ save / close
        def save_csv(self):
            if not any(d is not None for d in self.data.values()):
                W.QMessageBox.information(self, "Save CSV", "No data captured yet.")
                return
            path, _ = W.QFileDialog.getSaveFileName(self, "Save CSV", "scope.csv", "CSV (*.csv)")
            if not path:
                return
            d1, d2 = self.data[1], self.data[2]
            base = d1 if d1 is not None else d2
            with open(path, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["time_s", "CH1_V", "CH2_V"])
                for i in range(len(base[0])):
                    w.writerow([float(base[0][i]),
                                float(d1[1][i]) if d1 is not None else "",
                                float(d2[1][i]) if d2 is not None else ""])
            self.note(f"Saved {path}")

        def save_png(self):
            path, _ = W.QFileDialog.getSaveFileName(self, "Save PNG", "scope.png", "PNG (*.png)")
            if path:
                self.plot.grab().save(path)
                self.note(f"Saved {path}")

        def closeEvent(self, e):
            self.alive = False
            if self.scope:
                self.scope.close()
            e.accept()

    app = pg.mkQApp("TBS1072B Scope")
    app.setStyleSheet(STYLE)
    win = Win()
    win.show()
    code = app.exec() if hasattr(app, "exec") else app.exec_()
    sys.exit(code)


if __name__ == "__main__":
    run_gui()
