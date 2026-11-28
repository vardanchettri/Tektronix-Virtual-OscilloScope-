<div align="center">

# 🔬 Tektronix TBS1072B-EDU Virtual Oscilloscope

### Control your lab oscilloscope from your computer—measure, analyze, and export signals in one click.

[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/GUI-PySide6-41CD52?style=for-the-badge&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![PyQtGraph](https://img.shields.io/badge/Plotting-PyQtGraph-FF6F00?style=for-the-badge)](https://www.pyqtgraph.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)

<br />

**[💡 What Is This?](#-what-is-this)** • **[📸 Gallery](#-gallery)** • **[✨ Features](#-features)** • **[🚀 Quick Start](#-quick-start)** • **[🧑‍💻 Python API](#-python-api-for-developers)**

</div>

---

## 💡 What Is This?

An **oscilloscope** is an electronics lab instrument that draws electrical signals as live waves so engineers, students, and hobbyists can see what a circuit is doing in real time.

This project turns your computer into a **modern, mouse-friendly virtual front panel** for the **Tektronix TBS1072B-EDU** (and TBS1000B-series) oscilloscope over USB. Instead of squinting at a small screen or manually writing down numbers, you can:
- Control every channel and trigger setting with a click
- Drag interactive rulers across waveforms to measure time, frequency, and voltage
- Save crisp **PNG** screenshots or raw **CSV** data for lab reports and Excel
- Try everything right away using **Demo Mode**—no physical oscilloscope required!

---

## 📸 Gallery

<table>
  <tr>
    <td align="center" width="50%">
      <img src="assets/photo1.jpg" alt="Lab Setup" width="100%" /><br />
      <sub><b>1. Lab Setup</b> — Tektronix TBS1072B-EDU connected over USB</sub>
    </td>
    <td align="center" width="50%">
      <img src="assets/photo2.jpg" alt="Virtual Oscilloscope UI" width="100%" /><br />
      <sub><b>2. Live Interface</b> — Real-time dual-channel waveform display</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="assets/photo3.jpg" alt="Interactive Cursors" width="100%" /><br />
      <sub><b>3. Interactive Cursors</b> — Draggable time & voltage rulers with live readouts</sub>
    </td>
    <td align="center" width="50%">
      <img src="assets/photo4.jpg" alt="Signal Analysis" width="100%" /><br />
      <sub><b>4. Signal Analysis</b> — Clean waveform inspection and one-click export</sub>
    </td>
  </tr>
</table>

---

## ✨ Features

| Category | Capabilities |
| :--- | :--- |
| 🎛️ **Channel Controls (CH1 & CH2)** | On/Off, Volts/div (`2 mV` – `5 V`), vertical position nudge & center reset, coupling (`DC`, `AC`, `GND`), probe attenuation (`1×` – `1000×`), 20 MHz bandwidth limit, and invert. |
| ⏱️ **Horizontal & Trigger** | Time/div (`5 ns` – `50 s`), horizontal position control, edge trigger (`Rising`/`Falling`), mode (`Auto`/`Normal`), coupling (`DC`, `AC`, `HFRej`, `LFRej`, `NOISErej`), **50% Trigger**, and **Force Trigger**. |
| 📏 **Interactive Cursors** | Draggable `T1`/`T2` (time) and `V1`/`V2` (voltage) rulers with live `ΔT`, `1/ΔT`, `ΔV`, and `V @ T` readouts, plus one-click **Find Burst** detection. |
| 📊 **Live Measurements** | Continuous real-time `Vpp`, `Vrms`, `Mean`, and `Freq` readouts per channel. |
| 🔄 **Acquisition Modes** | `Sample`, `Peak Detect`, and `Average` (`4`, `16`, `64`, `128`), plus `Run`/`Stop`, `Single`, `Autoset`, `Push all`, and `Read from scope`. |
| 💾 **Export & Tools** | One-click **Save PNG** (plot capture), **Save CSV** (raw waveform data), built-in **SCPI Console**, and **Demo Mode** (simulated sine + gated burst). |

---

## 🚀 Quick Start

### 1. Prerequisites
- **Python 3.9+** ([Download Python](https://www.python.org/downloads/))
- **NI-VISA** or **TekVISA** for USB communication *(automatically falls back to `pyvisa-py` if unavailable)*.

### 2. Clone & Install
```bash
git clone [https://github.com/vardanchettri/Tektronix-Virtual-OscilloScope.git](https://github.com/vardanchettri/Tektronix-Virtual-OscilloScope.git)
cd Tektronix-Virtual-OscilloScope
pip install numpy pyvisa pyvisa-py pyusb pyqtgraph PySide6
```

### 3. Run the App
```bash
python tbs1072b_scope.py
```

1. Plug your Tektronix oscilloscope into your PC via USB.
2. Click **Refresh** to scan for connected instruments, then click **Connect**.
3. **No hardware handy?** Click **Demo** to test the full interface with simulated waveforms.

---

## 🧑‍💻 Python API (For Developers)

You can also import the `Scope` class directly in your own Python scripts to automate measurements without launching the GUI:

```python
from tbs1072b_scope import Scope

# Connect to the oscilloscope
scope = Scope("USB0::0x0699::0x0368::C012345::INSTR")

# Configure channel, timebase, and trigger
scope.set_scale(1, 0.5)
scope.set_coupling(1, "AC")
scope.set_timebase(1e-3)
scope.set_trigger(source="CH1", level=0.2, slope="RISe", mode="AUTO")

# Read waveform data (time and voltage arrays)
t, v = scope.read_channel(1)
print("Connected to:", scope.query("*IDN?"))

scope.close()
```

<details>
<summary>⚙️ <b>Auto-Connect Configuration (Click to expand)</b></summary>
<br />

To connect automatically on startup with your preferred settings, edit the `CONFIG` dictionary at the top of `tbs1072b_scope.py`:

```python
CONFIG = {
    "resource": "USB0::0x0699::0x0368::C012345::INSTR",
    "auto_connect": True,
}
```
</details>

<details>
<summary>🛠️ <b>Troubleshooting USB Connection (Click to expand)</b></summary>
<br />

- **Scope not appearing after clicking Refresh:** Make sure **NI-VISA** or **TekVISA** is installed and the USB cable is plugged into the rear USB Device port on the oscilloscope.
- **Permission errors on Linux:** Add a udev rule for Tektronix USB vendor ID `0x0699` and reload udev.
- **Testing without hardware:** Click **Demo** in the top bar to verify that the UI and plotting libraries work properly.
</details>

---

## 📄 License

Distributed under the **MIT License**. Feel free to use, modify, and share it for your own lab projects.

<div align="center">
  <sub>Built with Python, PySide6, and PyQtGraph • Made by <a href="https://github.com/vardanchettri">@vardanchettri</a></sub>
</div>
