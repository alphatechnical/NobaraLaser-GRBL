# NobaraLaser GRBL

![NobaraLaser GRBL Screenshot](screenshot.<img width="3653" height="1962" alt="Zrzut ekranu_20261209_175219" src="https://github.com/user-attachments/assets/d1442c79-f7b0-40f8-97f0-117207514212" />
png)

Native, lightweight GRBL laser engraver & 2-axis CNC controller for Linux (**Nobara / Fedora / Ubuntu / Debian**), built with **Python**, **PyQt6**, **Pillow**, and **Matplotlib**. No Wine or Windows dependencies required.

## Features
- **Native Linux GUI (PyQt6 + XCB):** Fast, lightweight interface with real-time serial console and manual GRBL command input.
- **Digital Readout (DRO) & Live Crosshair:** Real-time X/Y position tracking in millimeters on a live Matplotlib work-area grid.
- **Built-in Text, Image & G-code Engraver:** Type any text, load `.png` / `.jpg` / `.bmp` images with automatic whitespace cropping (**Auto-Crop**), or stream ready-made `.gcode` / `.nc` files.
- **Smart Positioning:** One-click **Auto-Center**, exact X/Y coordinate placement, **Set at Laser Position**, and **Frame (Obrys)** preview.
- **Safe Job Control (`v1.4.0`):** Real-time **Pause (`!`)** & **Resume (`~`)** with serial buffer synchronization, plus **Auto-Unlock (`$X`)** on Emergency Stop (`Ctrl-X`).
- **Bilingual Interface (EN / PL):** Instant one-click language switcher between English and Polish.

---

## How to Download & Run

### Option 1: One-Line Terminal Install & Run (Recommended)
Install dependencies and run the latest version directly from your terminal:

**Nobara / Fedora:**
```bash
sudo dnf install python3-pyqt6 python3-pyserial python3-pillow python3-matplotlib -y && wget -O nobara_laser.py https://raw.githubusercontent.com/alphatechnical/NobaraLaser-GRBL/main/nobara_laser.py && python3 nobara_laser.py
```

**Ubuntu / Debian / Linux Mint:**
```bash
sudo apt update && sudo apt install python3-pyqt6 python3-serial python3-pil python3-matplotlib wget -y && wget -O nobara_laser.py https://raw.githubusercontent.com/alphatechnical/NobaraLaser-GRBL/main/nobara_laser.py && python3 nobara_laser.py
```

### Option 2: Clone with Git
```bash
git clone https://github.com/alphatechnical/NobaraLaser-GRBL.git
cd NobaraLaser-GRBL
python3 nobara_laser.py
```

### Option 3: Download ZIP or Specific Release (Browser)
1. Go to the **[Releases page](https://github.com/alphatechnical/NobaraLaser-GRBL/releases)** (or click the green **`<> Code` → `Download ZIP`** button at the top of this page).
2. Download and extract the `.zip` archive of your chosen version (e.g., `v1.4.0`).
3. Open a terminal inside the extracted folder and run:
   ```bash
   python3 nobara_laser.py
   ```

*(Note: Make sure your Linux user is in the `dialout` group to access `/dev/ttyUSB0`: `sudo usermod -aG dialout $USER` and re-login).*

## License
Released under the **GNU General Public License v3.0 (GPLv3)**. Free to use, modify, and share.
