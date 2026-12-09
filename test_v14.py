import os
os.environ["QT_QPA_PLATFORM"] = "xcb"

import sys, time, re, serial, serial.tools.list_ports
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QComboBox, QLabel, QLineEdit, QSpinBox, QTextEdit,
    QGroupBox, QFileDialog, QCheckBox
)
from PyQt6.QtCore import QTimer
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

LANGS = {
    "EN": {
        "conn": "1. GRBL Board Connection", "refresh": "Refresh", "connect": "Connect", "disconnect": "Disconnect",
        "jog": "2. Manual Control (JOG)", "step": "Step [mm]:", "zero": "ZERO (0,0)", "home": "Home ($H)",
        "unlock": "Unlock ($X)", "focus": "Focus Beam (1%)", "off": "Laser Off (M5)",
        "gen": "3. Text & Image Generator", "txt": "Text to engrave:", "center": "Auto-Center on work area",
        "bx": "Bed X [mm]:", "by": "Bed Y [mm]:", "px": "Pos X [mm]:", "py": "Pos Y [mm]:",
        "at_laser": "Set at Laser", "w": "Width [mm]:", "pwr": "Power:", "spd": "Speed:",
        "frame": "Frame", "burn": "▶ ENGRAVE", "stop": "■ STOP", "send": "Send",
        "open_img": "Open Image (PNG/JPG)", "calib": "Show Calibration",
        "st_disc": "Status: Disconnected", "st_conn": "Status: Connected",
        "grid_title": "Project Preview", "cal_title": "Work Area Calibration",
        "lbl_frame": "Frame", "lbl_laser": "Laser Position", "lang_btn": "Język: Polski (PL)"
    },
    "PL": {
        "conn": "1. Połączenie z płytą GRBL", "refresh": "Odśwież", "connect": "Połącz", "disconnect": "Rozłącz",
        "jog": "2. Sterowanie ręczne (JOG)", "step": "Krok [mm]:", "zero": "ZERO (0,0)", "home": "Bazuj ($H)",
        "unlock": "Odblokuj ($X)", "focus": "Celownik (1%)", "off": "Wyłącz (M5)",
        "gen": "3. Generator napisu i obrazków", "txt": "Tekst do wypalenia:", "center": "Auto-Center na polu roboczym",
        "bx": "Stół X [mm]:", "by": "Stół Y [mm]:", "px": "Pos X [mm]:", "py": "Pos Y [mm]:",
        "at_laser": "Ustaw pod laserem", "w": "Szer. [mm]:", "pwr": "Moc:", "spd": "Prędkość:",
        "frame": "Obrys (Frame)", "burn": "▶ WYPAL", "stop": "■ STOP", "send": "Wyślij",
        "open_img": "Otwórz obrazek (PNG/JPG)", "calib": "Pokaż Kalibrację",
        "st_disc": "Status: Rozłączono", "st_conn": "Status: Połączono",
        "grid_title": "Podgląd Projektu", "cal_title": "Kalibracja Pola Roboczego",
        "lbl_frame": "Obrys (Frame)", "lbl_laser": "Pozycja Lasera", "lang_btn": "Language: English (EN)"
    }
}

class NobaraLaserApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NobaraLaser GRBL v1.4.0 (EN/PL)")
        self.resize(1180, 640)
        self.ser = None
        self.job_lines = []
        self.job_idx = 0
        self.loaded_img = None
        self.lang = "EN"
        self.cur_x = 0.0
        self.cur_y = 0.0
        self.wco_x = 0.0
        self.wco_y = 0.0
        self.crosshair = None

        self.init_ui()
        self.refresh_ports()
        self.update_preview()

        self.rx_timer = QTimer(self)
        self.rx_timer.timeout.connect(self.poll_serial)
        self.rx_timer.start(30)

        self.pos_timer = QTimer(self)
        self.pos_timer.timeout.connect(self.query_status)
        self.pos_timer.start(300)

        self.job_timer = QTimer(self)
        self.job_timer.timeout.connect(self.step_job)

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        left_panel = QVBoxLayout()
        self.btn_lang = QPushButton(LANGS[self.lang]["lang_btn"])
        self.btn_lang.clicked.connect(self.toggle_language)
        left_panel.addWidget(self.btn_lang)

        conn_group = QGroupBox("1. Połączenie z płytą GRBL")
        conn_layout = QHBoxLayout(conn_group)
        self.cmb_ports = QComboBox()
        btn_refresh = QPushButton("Odśwież")
        btn_refresh.clicked.connect(self.refresh_ports)
        self.btn_connect = QPushButton("Połącz")
        self.btn_connect.clicked.connect(self.toggle_connection)
        conn_layout.addWidget(self.cmb_ports)
        conn_layout.addWidget(btn_refresh)
        conn_layout.addWidget(self.btn_connect)
        left_panel.addWidget(conn_group)

        jog_group = QGroupBox("2. Sterowanie ręczne (JOG)")
        jog_layout = QVBoxLayout(jog_group)
        self.lbl_dro = QLabel("X: 0.00 mm   |   Y: 0.00 mm")
        self.lbl_dro.setStyleSheet("background-color: #111; color: #00e676; font-size: 18px; font-weight: bold; font-family: monospace; padding: 8px; border-radius: 4px;")
        jog_layout.addWidget(self.lbl_dro)
        step_row = QHBoxLayout()
        step_row.addWidget(QLabel("Krok [mm]:"))
        self.spin_step = QSpinBox()
        self.spin_step.setRange(1, 100)
        self.spin_step.setValue(10)
        step_row.addWidget(self.spin_step)
        jog_layout.addLayout(step_row)

        btn_up = QPushButton("▲ Y+")
        btn_up.clicked.connect(lambda: self.jog(0, self.spin_step.value()))
        jog_layout.addWidget(btn_up)

        mid_row = QHBoxLayout()
        btn_left = QPushButton("◄ X-")
        btn_left.clicked.connect(lambda: self.jog(-self.spin_step.value(), 0))
        btn_zero = QPushButton("ZERO (0,0)")
        btn_zero.setStyleSheet("background-color: #2e7d32; color: white; font-weight: bold;")
        btn_zero.clicked.connect(self.zero_work_pos)
        btn_home = QPushButton("Bazuj ($H)")
        btn_home.clicked.connect(self.home_machine)
        mid_row.addWidget(btn_home)
        btn_right = QPushButton("X+ ►")
        btn_right.clicked.connect(lambda: self.jog(self.spin_step.value(), 0))
        mid_row.addWidget(btn_left)
        mid_row.addWidget(btn_zero)
        mid_row.addWidget(btn_right)
        jog_layout.addLayout(mid_row)

        btn_down = QPushButton("▼ Y-")
        btn_down.clicked.connect(lambda: self.jog(0, -self.spin_step.value()))
        jog_layout.addWidget(btn_down)

        aux_row = QHBoxLayout()
        btn_unlock = QPushButton("Odblokuj ($X)")
        btn_unlock.setStyleSheet("background-color: #ef6c00; color: white; font-weight: bold;")
        btn_unlock.clicked.connect(lambda: self.send_cmd("$X"))
        btn_focus = QPushButton("Celownik (1%)")
        btn_focus.clicked.connect(lambda: self.send_cmd("M3 S10"))
        btn_off = QPushButton("Wyłącz (M5)")
        btn_off.clicked.connect(lambda: self.send_cmd("M5"))
        aux_row.addWidget(btn_unlock)
        aux_row.addWidget(btn_focus)
        aux_row.addWidget(btn_off)
        jog_layout.addLayout(aux_row)
        left_panel.addWidget(jog_group)

        text_group = QGroupBox("3. Generator napisu i obrazków")
        text_layout = QVBoxLayout(text_group)
        self.txt_engrave = QLineEdit("Please close door gently")
        self.txt_engrave.textChanged.connect(self.on_text_changed)
        text_layout.addWidget(QLabel("Tekst do wypalenia:"))
        text_layout.addWidget(self.txt_engrave)

        self.chk_center = QCheckBox("Auto-Center na polu roboczym (225 x 245 mm)")
        self.chk_center.stateChanged.connect(self.update_preview)
        text_layout.addWidget(self.chk_center)

        pos_row = QHBoxLayout()
        pos_row.addWidget(QLabel("Pos X [mm]:"))
        self.spin_pos_x = QSpinBox()
        self.spin_pos_x.setRange(0, 310)
        self.spin_pos_x.setValue(0)
        self.spin_pos_x.valueChanged.connect(self.update_preview)
        pos_row.addWidget(self.spin_pos_x)

        pos_row.addWidget(QLabel("Pos Y [mm]:"))
        self.spin_pos_y = QSpinBox()
        self.spin_pos_y.setRange(0, 250)
        self.spin_pos_y.setValue(0)
        self.spin_pos_y.valueChanged.connect(self.update_preview)
        pos_row.addWidget(self.spin_pos_y)

        btn_at_laser = QPushButton("Ustaw pod laserem")
        btn_at_laser.clicked.connect(self.place_at_laser)
        pos_row.addWidget(btn_at_laser)
        text_layout.addLayout(pos_row)

        params_row = QHBoxLayout()
        params_row.addWidget(QLabel("Szer. [mm]:"))
        self.spin_width = QSpinBox()
        self.spin_width.setRange(20, 310)
        self.spin_width.setValue(180)
        self.spin_width.valueChanged.connect(self.update_preview)
        params_row.addWidget(self.spin_width)

        params_row.addWidget(QLabel("Moc:"))
        self.spin_power = QSpinBox()
        self.spin_power.setRange(10, 1000)
        self.spin_power.setValue(350)
        params_row.addWidget(self.spin_power)

        params_row.addWidget(QLabel("Prędkość:"))
        self.spin_speed = QSpinBox()
        self.spin_speed.setRange(100, 6000)
        self.spin_speed.setValue(2000)
        params_row.addWidget(self.spin_speed)
        text_layout.addLayout(params_row)

        action_row = QHBoxLayout()
        btn_frame = QPushButton("Obrys (Frame)")
        btn_frame.clicked.connect(self.run_frame)
        btn_start = QPushButton("▶ WYPAL")
        btn_start.setStyleSheet("background-color: #c62828; color: white; font-weight: bold;")
        btn_start.clicked.connect(self.start_text_job)
        btn_stop = QPushButton("■ STOP")
        btn_stop.clicked.connect(self.emergency_stop)
        action_row.addWidget(btn_frame)
        action_row.addWidget(btn_start)
        self.btn_pause = QPushButton("❚❚ Pauza")
        self.btn_pause.clicked.connect(self.pause_job)
        self.btn_resume = QPushButton("▶ Wznów")
        self.btn_resume.clicked.connect(self.resume_job)
        action_row.addWidget(self.btn_pause)
        action_row.addWidget(self.btn_resume)
        action_row.addWidget(btn_stop)
        text_layout.addLayout(action_row)
        left_panel.addWidget(text_group)
        main_layout.addLayout(left_panel, 1)

        right_panel = QVBoxLayout()
        self.lbl_status = QLabel("Status: Rozłączono")
        right_panel.addWidget(self.lbl_status)

        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setMaximumHeight(130)
        self.console.setStyleSheet("background-color: #1e1e1e; color: #00e676; font-family: monospace;")
        right_panel.addWidget(self.console)

        cmd_row = QHBoxLayout()
        self.txt_cmd = QLineEdit()
        self.txt_cmd.setPlaceholderText("Komenda GRBL (np. $$, $X, $3=1)...")
        self.txt_cmd.returnPressed.connect(self.send_manual_cmd)
        btn_send = QPushButton("Wyślij")
        btn_send.clicked.connect(self.send_manual_cmd)
        cmd_row.addWidget(self.txt_cmd)
        cmd_row.addWidget(btn_send)
        right_panel.addLayout(cmd_row)

        tools_row = QHBoxLayout()
        btn_img = QPushButton("Otwórz obrazek (PNG/JPG)")
        btn_img.clicked.connect(self.load_image_file)
        btn_cal = QPushButton("Pokaż Kalibrację")
        btn_cal.clicked.connect(self.plot_kalibracja)
        tools_row.addWidget(btn_img)
        tools_row.addWidget(btn_cal)
        right_panel.addLayout(tools_row)

        self.btn_gcode = QPushButton("G-code (.nc/.gcode)")
        self.btn_gcode.clicked.connect(self.load_gcode_file)
        right_panel.addWidget(self.btn_gcode)
        self.fig = Figure(figsize=(5, 4), dpi=100)
        self.canvas = FigureCanvas(self.fig)
        self.ax = self.fig.add_subplot(111)
        right_panel.addWidget(self.canvas)
        main_layout.addLayout(right_panel, 1)
    def toggle_language(self):
        self.lang = "PL" if self.lang == "EN" else "EN"
        L = LANGS[self.lang]
        self.btn_lang.setText(L["lang_btn"])
        self.btn_connect.setText(L["disconnect"] if (self.ser and self.ser.is_open) else L["connect"])
        self.lbl_status.setText(L["st_conn"] if (self.ser and self.ser.is_open) else L["st_disc"])
        self.chk_center.setText(L["center"])
        self.update_preview()

    def update_crosshair_visual(self):
        if hasattr(self, "lbl_dro"): self.lbl_dro.setText(f"X: {self.cur_x:06.2f} mm   |   Y: {self.cur_y:06.2f} mm")
        if self.crosshair is not None:
            self.crosshair.set_data([self.cur_x], [self.cur_y])
            self.canvas.draw_idle()

    def zero_work_pos(self):
        self.send_cmd("G92 X0 Y0")
        self.cur_x, self.cur_y = 0.0, 0.0
        self.update_crosshair_visual()

    def jog(self, dx, dy):
        self.send_cmd(f"$J=G91 G21 X{dx} Y{dy} F3000")
        self.cur_x = round(max(0.0, min(310.0, self.cur_x + dx)), 2)
        self.cur_y = round(max(0.0, min(250.0, self.cur_y + dy)), 2)
        self.update_crosshair_visual()

    def plot_kalibracja(self):
        self.ax.clear()
        pts = np.array([[50, 50], [260, 210], [160, 30], [290, 150]])
        self.ax.scatter(pts[:, 0], pts[:, 1], color="red", s=60, zorder=5)
        self.ax.plot(pts[:, 0], pts[:, 1], "k-", label="Ścieżka testowa")
        self.crosshair, = self.ax.plot([self.cur_x], [self.cur_y], marker="+", markersize=14, markeredgewidth=2.5, color="#00c853", zorder=10, label="Pozycja Lasera")
        self.ax.set_xlim(0, 225); self.ax.set_ylim(0, 245)
        self.ax.set_aspect("equal", adjustable="box")
        self.ax.set_xlabel("X [mm]"); self.ax.set_ylabel("Y [mm]")
        self.ax.set_title("Kalibracja Pola Roboczego (225 x 245 mm)")
        self.ax.grid(True, linestyle="--", alpha=0.6)
        self.ax.legend(loc="upper right")
        self.fig.tight_layout()
        self.canvas.draw()

    def on_text_changed(self):
        self.loaded_img = None
        self.lang = "EN"
        self.update_preview()

    def load_image_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Wybierz obrazek", "", "Obrazy (*.png *.jpg *.jpeg *.bmp)")
        if not path: return
        img = Image.open(path).convert("L")
        inv = img.point(lambda p: 255 if p < 200 else 0)
        bbox = inv.getbbox()
        if bbox: img = img.crop(bbox)
        self.loaded_img = img
        self.console.append(f"--- Wczytano i przycięto obrazek: {path} ---")
        self.update_preview()

    def build_image_object(self):
        if self.loaded_img is not None: return self.loaded_img
        text = self.txt_engrave.text() or " "
        font = ImageFont.load_default(size=60)
        dummy = Image.new("L", (2000, 400), 255)
        bbox = ImageDraw.Draw(dummy).textbbox((0, 0), text, font=font)
        img = Image.new("L", (max(10, bbox[2]-bbox[0]+10), max(10, bbox[3]-bbox[1]+10)), 255)
        ImageDraw.Draw(img).text((-bbox[0]+5, -bbox[1]+5), text, fill=0, font=font)
        return img

    def home_machine(self):
        self.send_cmd("$H")
        self.cur_x, self.cur_y = 0.0, 0.0
        self.update_crosshair_visual()

    def place_at_laser(self):
        self.chk_center.setChecked(False)
        self.spin_pos_x.setValue(int(round(self.cur_x)))
        self.spin_pos_y.setValue(int(round(self.cur_y)))
        self.update_preview()

    def get_offsets(self, w, h):
        if hasattr(self, "chk_center") and self.chk_center.isChecked():
            ox = round(max(0.0, (225.0 - w) / 2.0), 2)
            oy = round(max(0.0, (245.0 - h) / 2.0), 2)
            return ox, oy
        if hasattr(self, "spin_pos_x"):
            return float(self.spin_pos_x.value()), float(self.spin_pos_y.value())
        return 0.0, 0.0

    def update_preview(self):
        _, w, h, segs = self.generate_text_gcode(with_segments=True)
        ox, oy = self.get_offsets(w, h)
        self.ax.clear()
        self.ax.plot([ox, ox+w, ox+w, ox, ox], [oy, oy, oy+h, oy+h, oy], "b--", linewidth=1, label="Obrys (Frame)")
        for x1, x2, y in segs[::2]:
            self.ax.plot([x1, x2], [y, y], color="#d32f2f", linewidth=1.1)
        self.crosshair, = self.ax.plot([self.cur_x], [self.cur_y], marker="+", markersize=14, markeredgewidth=2.5, color="#00c853", zorder=10, label="Pozycja Lasera")
        self.ax.set_xlim(0, 225); self.ax.set_ylim(0, 245)
        self.ax.set_aspect("equal", adjustable="box")
        self.ax.set_xlabel("X [mm]"); self.ax.set_ylabel("Y [mm]")
        self.ax.set_title(f"{LANGS[self.lang]['grid_title']}: {w} x {h} mm")
        self.ax.grid(True, linestyle="--", alpha=0.6)
        self.ax.legend(loc="upper right")
        self.fig.tight_layout()
        self.canvas.draw()

    def refresh_ports(self):
        self.cmb_ports.clear()
        for p in serial.tools.list_ports.comports():
            if "ttyUSB" in p.device or "ttyACM" in p.device: self.cmb_ports.addItem(p.device)
        if self.cmb_ports.count() == 0:
            for p in serial.tools.list_ports.comports(): self.cmb_ports.addItem(p.device)

    def toggle_connection(self):
        if self.ser and self.ser.is_open:
            self.job_timer.stop()
            try: self.ser.close()
            except Exception: pass
            self.ser = None
            self.btn_connect.setText("Połącz")
            self.lbl_status.setText("Status: Rozłączono")
        else:
            port = self.cmb_ports.currentText()
            if not port: return
            try:
                self.ser = serial.Serial(port, 115200, timeout=0.05)
                self.btn_connect.setText("Rozłącz")
                self.lbl_status.setText(f"Status: Połączono ({port})")
            except Exception as e:
                self.console.append(f"Błąd połączenia: {e}")

    def poll_serial(self):
        if not (self.ser and self.ser.is_open): return
        try:
            while self.ser.in_waiting:
                line = self.ser.readline().decode("utf-8", errors="ignore").strip()
                if not line: continue
                if line.startswith("<") and line.endswith(">"):
                    self.parse_status_report(line)
                    continue
                self.console.append(f"< {line}")
                if "ALARM" in line:
                    self.console.append("(!) ALARM KRAŃCÓWKI - odsuń wózek i kliknij Odblokuj ($X)")
        except Exception as e:
            self.console.append(f"Utracono USB: {e}")
            self.toggle_connection()

    def query_status(self):
        if self.ser and self.ser.is_open:
            try: self.ser.write(b"?")
            except Exception: pass

    def parse_status_report(self, line):
        wco = re.search(r"WCO:([-0-9.]+),([-0-9.]+)", line)
        if wco: self.wco_x, self.wco_y = float(wco.group(1)), float(wco.group(2))
        wpos = re.search(r"WPos:([-0-9.]+),([-0-9.]+)", line)
        mpos = re.search(r"MPos:([-0-9.]+),([-0-9.]+)", line)
        if wpos:
            self.cur_x, self.cur_y = float(wpos.group(1)), float(wpos.group(2))
            self.update_crosshair_visual()
        elif mpos:
            self.cur_x = round(float(mpos.group(1)) - self.wco_x, 2)
            self.cur_y = round(float(mpos.group(2)) - self.wco_y, 2)
            self.update_crosshair_visual()

    def send_cmd(self, cmd):
        if not (self.ser and self.ser.is_open): return
        try:
            self.console.append(f"> {cmd}")
            self.ser.write((cmd + "\n").encode("utf-8"))
            mx = re.search(r"G[01]\s+.*?X([-0-9.]+)", cmd)
            my = re.search(r"G[01]\s+.*?Y([-0-9.]+)", cmd)
            if mx or my:
                if mx: self.cur_x = float(mx.group(1))
                if my: self.cur_y = float(my.group(1))
                self.update_crosshair_visual()
        except Exception as e:
            self.console.append(f"Błąd wysyłania: {e}")

    def send_manual_cmd(self):
        cmd = self.txt_cmd.text().strip()
        if cmd: self.send_cmd(cmd); self.txt_cmd.clear()

    def pause_job(self):
        self.job_timer.stop()
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(b"!")
                self.console.append("--- PAUZA (Feed Hold !) ---")
            except Exception: pass

    def resume_job(self):
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(b"~")
                self.console.append("--- WZNOWIENIE (~) ---")
            except Exception: pass
        if self.job_idx < len(self.job_lines):
            self.job_timer.start(20)

    def emergency_stop(self):
        self.job_timer.stop()
        if self.ser and self.ser.is_open:
            try: self.ser.write(b"\x18"); time.sleep(0.4); self.ser.write(b"M5\n$X\n"); self.console.append("!!! STOP + Odblokowano ($X) !!!")
            except Exception: pass

    def generate_text_gcode(self, with_segments=False):
        target_w = float(self.spin_width.value())
        power, speed = self.spin_power.value(), self.spin_speed.value()
        img = self.build_image_object()
        w_px, h_px = img.size
        scale = target_w / w_px
        target_h, step_mm = h_px * scale, 0.25
        ox, oy = self.get_offsets(target_w, round(target_h, 1))
        gcode = ["G21", "G90", "M4 S0"]
        segs = []
        rows = max(1, int(target_h / step_mm))
        for r in range(rows):
            y_mm = round(oy + r * step_mm, 2)
            py = max(0, min(h_px - 1, int((rows - 1 - r) * (h_px / rows))))
            in_burn, x0 = False, ox
            for px in range(w_px):
                pixel = img.getpixel((px, py))
                x_mm = round(ox + px * scale, 2)
                if pixel < 128 and not in_burn:
                    gcode.append(f"G0 X{x_mm} Y{y_mm} S0"); in_burn, x0 = True, x_mm
                elif pixel >= 128 and in_burn:
                    gcode.append(f"G1 X{x_mm} Y{y_mm} S{power} F{speed}")
                    if with_segments: segs.append((x0, x_mm, y_mm))
                    in_burn = False
            if in_burn:
                xe = round(ox + w_px * scale, 2)
                gcode.append(f"G1 X{xe} Y{y_mm} S{power} F{speed}")
                if with_segments: segs.append((x0, xe, y_mm))
        gcode.extend(["M5", "G0 X0 Y0"])
        if with_segments: return gcode, target_w, round(target_h, 1), segs
        return gcode, target_w, round(target_h, 1)

    def run_frame(self):
        _, w, h = self.generate_text_gcode()
        ox, oy = self.get_offsets(w, h)
        for c in ["G21", "G90", "M3 S10", f"G0 X{ox} Y{oy}", f"G1 X{ox+w} Y{oy} F2500", f"G1 X{ox+w} Y{oy+h}", f"G1 X{ox} Y{oy+h}", f"G1 X{ox} Y{oy}", "M5", "G0 X0 Y0"]:
            self.send_cmd(c)

    def load_gcode_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open G-code", "", "G-code (*.gcode *.nc *.txt);;All (*)")
        if not path: return
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            self.job_lines = [l.strip() for l in f if l.strip() and not l.strip().startswith(";")]
        self.console.append(f"--- G-code: {path} ({len(self.job_lines)} linii) ---")
        if self.ser and self.ser.is_open and not self.job_timer.isActive():
            self.job_idx = 0
            self.job_timer.start(20)

    def start_text_job(self):
        if not (self.ser and self.ser.is_open) or self.job_timer.isActive(): return
        self.job_lines, w, h = self.generate_text_gcode()
        self.job_idx = 0
        self.job_timer.start(20)

    def step_job(self):
        if self.job_idx < len(self.job_lines):
            self.send_cmd(self.job_lines[self.job_idx])
            self.job_idx += 1
        else:
            self.job_timer.stop()
            self.console.append("--- Zakończono ---")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = NobaraLaserApp()
    win.show()
    sys.exit(app.exec())
