# TBS1072B-EDU Virtual Oscilloscope

A modern desktop interface and Python API for **Tektronix TBS1072B-EDU** (and TBS1000B-series) oscilloscopes, built with **PySide6** and **pyqtgraph**.

## Features

- **Channel Controls (CH1 & CH2):** On/Off, Volts/div (`2 mV` – `5 V`), vertical position nudge & center reset, coupling (`DC`, `AC`, `GND`), probe attenuation (`1×` – `1000×`), 20 MHz bandwidth limit, and invert.
- **Horizontal Controls:** Time/div (`5 ns` – `50 s`) and horizontal position nudge/reset.
- **Trigger Controls:** Edge trigger with source (`CH1`/`CH2`), slope (`Rising`/`Falling`), mode (`Auto`/`Normal`), coupling (`DC`, `AC`, `HFRej`, `LFRej`, `NOISErej`), level nudge, `50%` level set, and `Force trigger`.
- **Acquisition & Sync:** `Sample`, `Peak`, and `Average` (`4`, `16`, `64`, `128`) modes; `Run`/`Stop`, `Single`, `Autoset`, `Push all`, and `Read from scope`.
- **Live Measurements:** Real-time `Vpp`, `Vrms`, `Mean`, and `Freq` readouts per channel.
- **Interactive Cursors:** Draggable `T1`/`T2` (time) and `V1`/`V2` (voltage) cursors showing `ΔT`, `1/ΔT`, `T1`, `T2`, `ΔV`, `V1`, `V2`, `V @ T1`, and `V @ T2`, plus one-click **Find burst** detection.
- **Built-in Utilities:** Interactive **SCPI console**, **Save CSV** (waveform data), **Save PNG** (plot capture), and **Demo mode** (simulated sine + gated burst — no hardware required).

## Prerequisites

- **Python 3.9+**
- **NI-VISA** or **TekVISA** installed for USB communication (automatically falls back to `pyvisa-py` if unavailable).

## Installation

```bash

git clone [https://github.com/vardanchettri/Tektronix-Virtual-OscilloScope.git](https://github.com/vardanchettri/Tektronix-Virtual-OscilloScope.git)
cd Tektronix-Virtual-OscilloScope
pip install numpy pyvisa pyvisa-py pyusb pyqtgraph PySide6
```

*(Note: The script also checks and installs missing dependencies automatically on first run.)*

## Usage

### 1. GUI Application

```bash
python tbs1072b_scope.py
```

1. Click **Refresh** to scan for connected VISA instruments (or type a resource string such as `TCPIP0::192.168.1.50::INSTR`).
2. Click **Connect** to start live acquisition, or click **Demo** to test the UI and cursors without a physical scope.

To auto-connect on startup with custom defaults, edit the `CONFIG` dictionary at the top of `tbs1072b_scope.py`:

```python
CONFIG = {
    "resource": "USB0::0x0699::0x0368::C012345::INSTR",
    "auto_connect": True,
    ...
}
```

### 2. Python API (Headless / Scripting)

You can import the `Scope` class directly in your own scripts without launching the GUI:

```python
from tbs1072b_scope import Scope

s = Scope("USB0::0x0699::0x0368::C012345::INSTR")
s.set_scale(1, 0.5)
s.set_coupling(1, "AC")
s.set_timebase(1e-3)
s.set_trigger(source="CH1", level=0.2, slope="RISe", mode="AUTO")

t, v = s.read_channel(1)
print(s.query("*IDN?"))
s.send("ACQuire:STATE STOP")
s.close()
```

## License

MIT
