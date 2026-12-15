# NobaraLaser Paint & CAD v2.5 — Native Linux GRBL Laser Controller

![Python](https://shields.io)
![PyQt6](https://shields.io)
![Platform](https://shields.io)
![License](https://shields.io)

**NobaraLaser Paint & CAD** is a native Linux desktop application designed by **Alphatechnical** for creating vector/raster laser projects and directly controlling **GRBL** laser engravers (specifically tuned and tested on **Creality CR-Laser Falcon 10W**, `400 × 415 mm` work area).

It eliminates the need for Windows-only software or Wine wrappers on modern Linux distributions (Wayland & X11) by combining a smooth 60 FPS Paint/CAD workspace with real-time USB CDC serial flow control.

---

## Key Features

- **Native 60 FPS Paint & CAD Workspace (`400 × 415 mm`):**
  - Millimeter grid (`10 mm` minor / `50 mm` major) with edge ruler markings (`0–400 mm`).
  - Built-in drawing tools: **Select/Move**, **Freehand Pencil**, **Line**, **Rectangle**, **Circle/Oval**, **Star**, **Eraser**, **Undo**, and **Auto-Center**.
  - **Custom Typography & Image Import:** Add multi-line text using any system font (`QFontComboBox`) or import high-resolution raster graphics (`.png`, `.jpg`, `.bmp`) and pre-generated `.gcode` files.
- **1:1 Hybrid Vector & Raster G-code Generator:**
  - Automatically renders typography and bitmap images at `1:1` screen scale (`0.25 mm` scanline density) while exporting geometric shapes and bounding frames as fast, continuous vector toolpaths (`G0` / `G1`).
  - Built-in workspace boundary protection (`0..400 mm` X / `0..415 mm` Y) prevents mechanical crashes against frame limits.
- **Multi-Pass Cutting & Live Machine Control:**
  - Configurable **Laser Power (`S0–S1000`)**, **Feed Speed (`mm/min`)**, and **Passes (`1–10`)** for cutting plywood and engraving wood/acrylic.
  - Full manual control (`JOG` X/Y), Homing (`$H`), Work Zero (`G92 X0 Y0`), Unlock (`$X`), `1%` Focus crosshair, **Frame** preview, real-time Pause (`!`), Resume (`~`), Emergency Stop (`Ctrl+X`), and interactive GRBL console.
- **ESP32-S3 USB CDC Support (`/dev/ttyACM0`):**
  - Proper `DTR=True` serial initialization and real-time `ok` buffer flow-control with automatic watchdog recovery so dense vector curves never overflow the controller buffer.

---

## System Requirements & Installation

### 1. Nobara Linux / Fedora (Recommended)
```bash
sudo dnf install -y python3 python3-pyqt6 python3-pyserial python3-numpy python3-pillow
```

### 2. Ubuntu / Debian / Linux Mint
```bash
sudo apt update && sudo apt install -y python3 python3-pyqt6 python3-serial python3-numpy python3-pil
```

### 3. Clone & Run
```bash
git clone https://github.com/alphatechnical/NobaraLaser-GRBL.git
cd NobaraLaser-GRBL
python3 nobara_laser.py
```

*(Note: Ensure your user belongs to the `dialout` group to access `/dev/ttyACM0` or `/dev/ttyUSB0` without `sudo`: `sudo usermod -aG dialout $USER` and log out/in).*

---

## Recommended Starting Parameters (Creality Falcon 10W)

| Material | Operation | Power (`S0–1000`) | Speed (`mm/min`) | Passes |
| :--- | :--- | :---: | :---: | :---: |
| Birch Plywood (3 mm) | Solid Text / Logo Engraving | `350 – 450` | `2500 – 3000` | `1` |
| Birch Plywood (3 mm) | Vector Outline / Score | `500` | `1500` | `1` |
| Birch Plywood (3 mm) | Through-Cut (with Air Assist) | `950 – 1000` | `350 – 450` | `2 – 3` |
| Birch Plywood (3 mm) | Through-Cut (without Air Assist) | `950` | `400` | `3 – 4` |

---

## Project Origin
Developed and maintained by **Alphatechnical** (`https://github.com/alphatechnical`).
