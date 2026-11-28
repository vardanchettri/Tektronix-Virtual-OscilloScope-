<div align="center">



<!-- Header Banner -->

<!-- Header Banner -->
<img src="https://capsule-render.vercel.app/api?type=waving&amp;color=0:0f172a,50:0284c7,100:06b6d4&amp;height=200&amp;section=header&amp;text=Tektronix%20TBS1072B-EDU&amp;fontSize=42&amp;fontColor=ffffff&amp;fontAlignY=38&amp;desc=Virtual%20Oscilloscope%20and%20Python%20API&amp;descSize=18&amp;descAlignY=60&amp;descColor=e0f2fe" width="100%" />

**A complete desktop front panel for your lab oscilloscope—control every setting, measure pulse widths manually with time cursors, locate burst pulses, and export waveforms in one click.**

<br />

[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/GUI-PySide6-00C853?style=for-the-badge&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![PyQtGraph](https://img.shields.io/badge/Plotting-PyQtGraph-FF6D00?style=for-the-badge)](https://www.pyqtgraph.org/)
[![PyVISA](https://img.shields.io/badge/Hardware-PyVISA-7C3AED?style=for-the-badge)](https://pyvisa.readthedocs.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B?style=for-the-badge)](LICENSE)

<br />

[Overview](#overview) • [Gallery](#gallery) • [Key Highlights](#key-highlights) • [Full Feature Set](#full-feature-set) • [Quick Start](#quick-start) • [Python API](#python-api)

</div>

---

## Overview

An **oscilloscope** displays electrical signals as live waveforms so engineers, students, and hobbyists can see how a circuit behaves in real time.

This application connects a **Tektronix TBS1072B-EDU** (and TBS1000B-series) oscilloscope to your computer over USB, giving you a clean, responsive virtual interface that lets you perform **all standard oscilloscope operations** right from your desktop. Instead of working on a small built-in screen or turning physical knobs for every adjustment, you get full control over channels, timebase, triggering, manual cursor measurements, and instant data export.

> [!TIP]
> **No oscilloscope on your desk?** Launch the app and click **Demo** in the top bar to explore the entire interface—including manual time cursors and simulated gated burst pulses—without any hardware connected.

---

## Gallery

<table>
  <tr>
    <td align="center" width="50%">
      <img src="assets/photo1.jpg.jpeg" alt="Lab Setup" width="100%" /><br />
      <sub><b>1. Lab Setup</b> — Tektronix TBS1072B-EDU connected over USB</sub>
    </td>
    <td align="center" width="50%">
      <img src="assets/photo2.jpg.jpeg" alt="Virtual Oscilloscope UI" width="100%" /><br />
      <sub><b>2. Live Interface</b> — Real-time dual-channel waveform display</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="assets/photo3.jpg.jpeg" alt="Manual Time Cursors" width="100%" /><br />
      <sub><b>3. Manual Time Cursors</b> — Measuring pulse width from rising edge to falling edge</sub>
    </td>
    <td align="center" width="50%">
      <img src="assets/photo4.jpg.jpeg" alt="Burst Pulse Inspection" width="100%" /><br />
      <sub><b>4. Burst & Signal Analysis</b> — Locating burst pulses and exporting data</sub>
    </td>
  </tr>
</table>

---

## Key Highlights

### Manual Time Cursors (Pulse Width & Edge Timing)
Inspired by real benchtop workflow, the interface includes draggable **Time Cursors (`T1` and `T2`)** so you can measure signals manually with your mouse. Simply drop `T1` on the **rising edge** of a pulse and `T2` on the **falling edge** (or across a full cycle) to get instant, live readouts of:
- **Exact Time Difference (`ΔT`)** — ideal for measuring pulse width, rise/fall intervals, and delays
- **Equivalent Frequency (`1/ΔT`)** — automatically calculated from your cursor spacing
- **Individual Cursor Positions (`T1`, `T2`)** and signal voltage at each point

### Burst Pulse Detection (`Find Burst`)
Directly motivated by oscilloscope burst analysis, the built-in **Find Burst** option automatically locates gated burst pulses on screen and snaps your cursors right onto the burst envelope. From there, you can fine-tune the cursors manually to measure burst duration, pulse spacing, or carrier timing without hunting through the waveform.

### Complete Oscilloscope Control
Everything you would normally do on the physical Tektronix front panel—scaling voltage, shifting position, changing timebase, setting edge triggers, running single-shot captures, or switching acquisition modes—is built into one clean desktop layout.

---

## Full Feature Set

| Category | Capabilities |
| :--- | :--- |
| ![CH1 & CH2](https://img.shields.io/badge/Channels-CH1%20%26%20CH2-EAB308?style=flat-square) | On/Off, Volts/div (`2 mV` – `5 V`), vertical position nudge & center reset, coupling (`DC`, `AC`, `GND`), probe attenuation (`1×` – `1000×`), 20 MHz bandwidth limit, and signal invert. |
| ![Trigger](https://img.shields.io/badge/Horizontal-Timebase%20%26%20Trigger-0284C7?style=flat-square) | Time/div (`5 ns` – `50 s`), horizontal position control, edge trigger (`Rising`/`Falling`), mode (`Auto`/`Normal`), coupling (`DC`, `AC`, `HFRej`, `LFRej`, `NOISErej`), **50% Trigger**, and **Force Trigger**. |
| ![Cursors](https://img.shields.io/badge/Analysis-Time%20Cursors%20%26%20Burst-EC4899?style=flat-square) | Manual draggable time cursors (`T1`/`T2`) for rising-to-falling edge pulse measurements, live `ΔT` and `1/ΔT` readouts, and one-click **Find Burst** detection. |
| ![Measurements](https://img.shields.io/badge/Readouts-Live%20Measurements-10B981?style=flat-square) | Continuous real-time `Vpp`, `Vrms`, `Mean`, and `Freq` readouts per channel. |
| ![Acquisition](https://img.shields.io/badge/Capture-Acquisition%20Modes-8B5CF6?style=flat-square) | `Sample`, `Peak Detect`, and `Average` (`4`, `16`, `64`, `128`), plus `Run`/`Stop`, `Single`, `Autoset`, `Push all`, and `Read from scope`. |
| ![Export](https://img.shields.io/badge/Tools-Export%20%26%20SCPI-F97316?style=flat-square) | One-click **Save PNG**, **Save CSV** (raw waveform data), built-in **SCPI Console**, and **Demo Mode** (simulated sine + gated burst). |

---

## Quick Start

### 1. Prerequisites
- **Python 3.9+** ([Download Python](https://www.python.org/downloads/))
- **NI-VISA** or **TekVISA** for USB communication *(automatically falls back to `pyvisa-py` if unavailable)*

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
3. **No hardware handy?** Click **Demo** to test the interface with simulated sine and burst waveforms.

---

## Python API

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

> [!NOTE]
> The script automatically checks for missing Python dependencies on startup, so it can also be run directly in a fresh environment.

<details>
<summary><b>Auto-Connect Configuration</b></summary>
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
<summary><b>Troubleshooting USB Connection</b></summary>
<br />

- **Scope not appearing after clicking Refresh:** Make sure **NI-VISA** or **TekVISA** is installed and the USB cable is plugged into the rear USB Device port on the oscilloscope.
- **Permission errors on Linux:** Add a udev rule for Tektronix USB vendor ID `0x0699` and reload udev.
- **Testing without hardware:** Click **Demo** in the top bar to verify that the UI and plotting libraries work properly.
</details>

---

## License

Distributed under the **MIT License**.

<div align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:06b6d4,50:0284c7,100:0f172a&height=100&section=footer" width="100%" />
  <sub>Built with Python, PySide6, and PyQtGraph • <a href="https://github.com/vardanchettri">@vardanchettri</a></sub>
</div>
