# NobaraLaser GRBL
![NobaraLaser GRBL Screenshot](Zrzut%20ekranu_20261208_115115.png)

Native, lightweight GRBL laser engraver & 2-axis CNC controller for Linux (**Nobara / Fedora / Ubuntu / Debian**), built with **Python**, **PyQt6**, **Pillow**, and **Matplotlib**. No Wine or Windows dependencies required.

## Features
- **Native Linux GUI (PyQt6 + XCB):** Fast, lightweight interface with real-time serial console and manual GRBL command input.
- **Digital Readout (DRO) & Live Crosshair:** Real-time X/Y position tracking in millimeters on a live Matplotlib work-area grid.
- **Built-in Text, Image & G-code Engraver:** Type any text, load `.png` / `.jpg` / `.bmp` images with automatic whitespace cropping (**Auto-Crop**), or stream ready-made `.gcode` / `.nc` files.
- **Smart Positioning:** One-click **Auto-Center**, exact X/Y coordinate placement, **Set at Laser Position**, and **Frame (Obrys)** preview.
- **Bilingual Interface (EN / PL):** Instant one-click language switcher between English and Polish.
- **Safety Controls:** Instant Soft-Reset (`Ctrl-X` / `STOP`), Hard Limit unlock (`$X`), and low-power focus beam (`1%`).

## Quick One-Line Download & Run

### Nobara / Fedora:
```bash
sudo dnf install python3-pyqt6 python3-pyserial python3-pillow python3-matplotlib -y && wget -O nobara_laser.py https://githubusercontent.com && python3 nobara_laser.py
```

### Ubuntu / Debian / Linux Mint:
```bash
sudo apt update && sudo apt install python3-pyqt6 python3-serial python3-pil python3-matplotlib wget -y && wget -O nobara_laser.py https://githubusercontent.com && python3 nobara_laser.py
```

*(Note: Make sure your Linux user is in the `dialout` group to access `/dev/ttyUSB0`: `sudo usermod -aG dialout $USER` and re-login).*

## License
Released under the **GNU General Public License v3.0 (GPLv3)**. Free to use, modify, and share.
