# STM32 ToF Gesture Lock

A touchless, gesture-controlled door lock built on an **STM32 NUCLEO-L476RG**, an **8×8 VL53L5CX Time-of-Flight (ToF) sensor**, an on-device **NanoEdge AI** classifier, and an **SG90 micro-servo** actuator, paired with a Python Tkinter desktop application.

> **Built at the STMicroelectronics / Grenoble INP – Phelma Hackathon (Grenoble, France)**
> *Subject 1 — Dynamic Gesture Recognition*

---

## Overview

Instead of touching a keypad or keypad screen, users unlock a door by performing a secret sequence of 3 mid-air hand gestures above a Time-of-Flight sensor.

1. **Sensing (`VL53L5CX` on `X-NUCLEO-53L5A1`)** — Captures an 8×8 depth grid at 15 Hz within a 40–350 mm window (closest-target mode).
2. **Signal Processing (`Src/signal.c`)** — Isolates the hand (150 mm depth window behind the closest point), tracks 4 features per frame (`x`, `y`, `distance`, `surface`), segments each hand pass, and linearly resamples the trajectory to **32 timestamps × 4 axes = 128 normalized values (`0..100`)**.
3. **On-Device AI (`model/` → `Src/libneai.a`)** — Classifies the 128-value trajectory directly on the Cortex-M4 MCU into one of **4 gestures**:
   - `PUSH`
   - `DOWN`
   - `DIAGONAL_DOWN_RIGHT`
   - `DIAGONAL_DOWN_LEFT`
4. **Decision & Actuation (`Src/decision.c`)** — Filters predictions by confidence (`≥ 75%`), Top-1/Top-2 probability margin (`≥ 25%`), and cooldown (`700 ms`), streams accepted gesture names over USB serial, and drives an **SG90 servo** (`PC6`) + **status LED** (`PC8`) when unlocked.
5. **Desktop Interface (`tools/tof_door_lock.py`)** — Tkinter GUI featuring three interactive modes:
   - **3-Door Lock Mode**: Three animated doors, each protected by a 3-gesture sequence (sliding-window matching, code visibility toggle, randomize codes).
   - **House Mode**: A single front door (default sequence: `PUSH → DOWN → DIAGONAL_DOWN_RIGHT`) that sends serial open/close commands (`O` / `C`) to physically actuate the SG90 servo and LED, with a 4 s auto-lock countdown.
   - **Game Mode**: Progressive gesture-reaction survival mode (1–3 doors, safe vs. trap doors, and a tightening countdown timer from Room 10 onward).

Built-in **Test Input** buttons at the bottom of the window let you test every mode without connecting hardware.

---

## Repository Structure

```text
stm32-tof-lock/
├── NUCLEO_L476RG_TOF_TEMPLATE/   # STM32CubeIDE firmware project (STM32L476RG + X-NUCLEO-53L5A1)
│   ├── Inc/app_config.h          # Sensor, signal, decision thresholds, and servo PWM settings
│   ├── Inc/NanoEdgeAI.h          # Deployed 4-class NanoEdge AI header
│   ├── Src/signal.c              # Hand segmentation & 32×4 trajectory resampling
│   ├── Src/decision.c            # Confidence/margin/cooldown filter + TIM3 SG90 servo & LED control
│   ├── Src/app.c                 # Main loop (datalog & NanoEdge inference modes)
│   └── Src/libneai.a             # Compiled NanoEdge AI static library
├── model/                        # Exported NanoEdge AI Studio 4-class model package (metadata, params, emulators)
├── data/                         # Recorded gesture CSV datasets (11 gestures: 90 train + 20–23 test each)
│   └── test/                     # Holdout validation recordings
├── tools/
│   ├── tof_door_lock.py          # Main Tkinter application (Lock, House + Servo, and Game modes)
│   ├── template_logger_gui.py    # GUI data collector for recording new gestures (APP_MODE_DATALOG)
│   ├── template_logger.py        # CLI data collector
│   ├── collecte_nanoedge.py      # Shared data collection UI/CLI backend
│   ├── collecte_coeur.py         # Shared profile & CSV handling core
│   └── profil_collecte.json      # Collection profile configured for the 4 active classes -> ../data
└── requirements.txt              # Python dependencies (pyserial)
```

---

## Hardware & Wiring

| Component | Connection | Notes |
|---|---|---|
| **STM32 NUCLEO-L476RG** | USB (ST-LINK) | Virtual COM port (`USART2`, **115200 baud, 8N1**) |
| **X-NUCLEO-53L5A1** | Arduino headers | VL53L5CX 8×8 ToF sensor over I²C |
| **SG90 Micro-Servo** | Signal → `PC6` (ST Morpho `CN10` pin 4), `5V`, `GND` | `TIM3_CH1` 50 Hz PWM (`500 µs` open / `1000 µs` closed; auto-closes after 4 s) |
| **Status LED** | Anode (+ resistor) → `PC8` (ST Morpho `CN10` pin 2), `GND` | Lights up while the lock is open |
| **Onboard `LD2` & `B1`** | Built-in | `LD2` shows hand detection when ready; `B1` prints gesture counters over UART |

> If the ToF shield is not mounted, the firmware in `APP_MODE_NANOEDGE` gracefully falls back to **servo/UART-only mode** so you can still test servo actuation from the PC app.

---

## AI Model & Dataset

During the hackathon we recorded **11 gesture classes** (90 training samples + 20–23 validation samples per class, stored in [`data/`](data/README.md)) and iteratively pruned overlapping upward/horizontal/circular trajectories down to the **4 most robust classes** (`PUSH`, `DOWN`, `DIAGONAL_DOWN_RIGHT`, `DIAGONAL_DOWN_LEFT`) for reliable live unlocking.

| Property | Value |
|---|---|
| Tool | NanoEdge AI Studio 5.3.0 |
| Model Type | 4-Class MLP Classifier (`sigmoid`, layers `[35, 130, 85]`) |
| Preprocessing | `detrend (average)` |
| Input Signal | 32 timestamps × 4 axes (`x`, `y`, `distance`, `surface`) = 128 floats |
| Benchmark Performance | **94.0%** main KPI / **92.1%** score |
| Estimated Footprint | **1.19 KB RAM** / **31.1 KB Flash** |
| Library Artifacts | [`model/`](model/) (deployed in [`NUCLEO_L476RG_TOF_TEMPLATE/Src/libneai.a`](NUCLEO_L476RG_TOF_TEMPLATE/Src/libneai.a)) |

---

## Quick Start

### 1. Run the Desktop Application

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
python tools/tof_door_lock.py
```

Optional CLI flags:

```bash
python tools/tof_door_lock.py --port COM5 --baud 115200
```

Select the ST-LINK serial port and click **Connect**, or use the **Test Input** buttons at the bottom of the window to try all three modes without hardware.

### 2. Build & Flash the Firmware

See [`NUCLEO_L476RG_TOF_TEMPLATE/README.md`](NUCLEO_L476RG_TOF_TEMPLATE/README.md) for STM32CubeIDE import, build, and configuration instructions. The firmware is preconfigured with `APP_MODE_NANOEDGE` (`1`) and the deployed 4-class model.

### 3. (Optional) Collect New Gesture Data

1. Set `#define APP_MODE APP_MODE_DATALOG` in [`NUCLEO_L476RG_TOF_TEMPLATE/Inc/app_config.h`](NUCLEO_L476RG_TOF_TEMPLATE/Inc/app_config.h), rebuild, and flash.
2. Run the GUI logger (writes CSVs directly to [`data/`](data/)):
   ```bash
   python tools/template_logger_gui.py
   # Or test without hardware:
   python tools/template_logger_gui.py --demo
   ```

---

## Serial Protocol (`115200 baud, 8N1`)

- **Board → PC**:
  - Accepted gesture: `<CLASS_NAME>\r\n` (e.g., `DIAGONAL_DOWN_RIGHT`)
  - Diagnostics / rejected gestures / cooldown / servo state: lines prefixed with `# ` (displayed in status bar, ignored as gestures)
- **PC → Board** (single-byte commands):
  - `O` / `o`: Unlock SG90 servo (`PC6`) and turn ON external status LED (`PC8`); auto-closes after 4 s
  - `C` / `c`: Immediately lock servo and turn OFF status LED
  - `h` (or onboard blue button `B1`): Print per-class recognition counters

---

## Acknowledgments

Created during the **STMicroelectronics / Grenoble INP – Phelma Hackathon** in **Grenoble, France**, building on the official hackathon `tof_template` starter for `NUCLEO-L476RG` + `X-NUCLEO-53L5A1` + NanoEdge AI Studio.
