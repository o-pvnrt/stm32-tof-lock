# STM32L476RG Firmware (`NUCLEO_L476RG_TOF_TEMPLATE`)

STM32CubeIDE project for the **STM32 ToF Gesture Lock**, targeting a **NUCLEO-L476RG** paired with an **X-NUCLEO-53L5A1** (VL53L5CX 8×8 ToF sensor), an SG90 servo, and a deployed 4-class NanoEdge AI classifier.

*(The directory name `NUCLEO_L476RG_TOF_TEMPLATE` is kept intact so STM32CubeIDE project metadata `.project`, `.cproject`, and `.ioc` import cleanly without reconfiguration.)*

## Build & Flash (STM32CubeIDE)

1. Open **STM32CubeIDE**.
2. Go to **File → Import → General → Existing Projects into Workspace** and select this directory (`NUCLEO_L476RG_TOF_TEMPLATE`). Keep *Copy projects into workspace* unchecked.
3. Build (**Project → Build Project**) and flash via the onboard **ST-LINK**.
4. Connect a serial terminal or [`tools/tof_door_lock.py`](../tools/tof_door_lock.py) to the ST-LINK virtual COM port at **115200 baud, 8N1**.

## Key Source Files

| File | Role |
|---|---|
| `Inc/app_config.h` | Central configuration: `APP_MODE`, ToF range (`40–350 mm`), signal size (`32 × 4 = 128`), decision thresholds, and SG90 PWM timings |
| `Src/signal.c` | Hand extraction (`150 mm` depth window), 4-axis feature tracking (`x`, `y`, `distance`, `surface`), gesture segmentation, and 32-step linear resampling |
| `Src/decision.c` | Confidence (`≥ 0.75`), Top-1/Top-2 margin (`≥ 0.25`), and cooldown (`700 ms`) filtering; `TIM3_CH1` PWM driver for the SG90 servo on `PC6` and status LED on `PC8` |
| `Src/app.c` | Main loop connecting the sensor, signal builder, NanoEdge classifier (or CSV logger), and serial command handler |
| `Inc/NanoEdgeAI.h` & `Src/libneai.a` | Deployed 4-class NanoEdge AI MLP library (`PUSH`, `DOWN`, `DIAGONAL_DOWN_RIGHT`, `DIAGONAL_DOWN_LEFT`) |

## Operating Modes (`Inc/app_config.h`)

- `APP_MODE_NANOEDGE` (`1`, default): Classifies gestures on-device, prints accepted class names over UART, and accepts `'O'` / `'C'` serial commands to unlock/lock the SG90 servo.
- `APP_MODE_DATALOG` (`0`): Streams each segmented 128-value gesture as a CSV line for recording new datasets with [`tools/template_logger_gui.py`](../tools/template_logger_gui.py).

## Hardware Pins

- **VL53L5CX ToF sensor**: Arduino headers via `X-NUCLEO-53L5A1` (I²C)
- **SG90 Servo PWM**: `PC6` — ST Morpho `CN10` pin 4 (`TIM3_CH1`, 50 Hz, `500 µs` open / `1000 µs` closed, PWM cut after `700 ms` settle, auto-close after `4000 ms`)
- **External Status LED**: `PC8` — ST Morpho `CN10` pin 2 (HIGH while unlocked)
- **UART**: `USART2` via ST-LINK virtual COM port (115200 baud)

## Deploying a Different NanoEdge AI Model

Replace `Inc/NanoEdgeAI.h` and `Src/libneai.a` with the newly exported library (compiled for STM32L476RG with `mfloat-abi=hard` and `fshort-enums`), run **Project → Clean**, and rebuild. A compile-time check verifies that the model input size matches `SIGNAL_LEN` (`128`).
