python
import sys
import time
import threading
import serial
import serial.tools.list_ports
from PIL import Image, ImageDraw, ImageFont
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QComboBox, QLabel, QLineEdit, QSpinBox, QTextEdit, QGroupBox, QFileDialog
)
from PyQt6.QtCore import pyqtSignal, QObject

class SerialSignals(QObject):
    log = pyqtSignal(str)
    status = pyqtSignal(str)

class NobaraLaserApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NobaraLaser GRBL - Natywny Sterownik CNC")
        self.resize(800, 560)
        self.ser = None
        self.running_job = False
        self.signals = SerialSignals()
        self.signals.log.connect(self.append_log)
        self.signals.status.connect(self.lbl_status.setText if hasattr(self, 'lbl_status') else lambda x: None)

        self.init_ui()
        self.refresh_ports()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)

        # --- LEWA KOLUMNA: Połączenie i Sterowanie Ręczne ---
        left_panel = QVBoxLayout()

        # Grupa połączenia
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

        # Grupa JOG (Strzałki)
        jog_group = QGroupBox("2. Sterowanie ręczne (JOG)")
        jog_layout = QVBoxLayout(jog_group)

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
        btn_zero.clicked.connect(lambda: self.send_cmd("G92 X0 Y0"))
        btn_right = QPushButton("X+ ►")
        btn_right.clicked.connect(lambda: self.jog(self.spin_step.value(), 0))
        mid_row.addWidget(btn_left)
        mid_row.addWidget(btn_zero)
        mid_row.addWidget(btn_right)
        jog_layout.addLayout(mid_row)

        btn_down = QPushButton("▼ Y-")
        btn_down.clicked.connect(lambda: self.jog(0, -self.spin_step.value()))
        jog_layout.addWidget(btn_down)

        # Przyciski pomocnicze lasera
        aux_row = QHBoxLayout()
        btn_unlock = QPushButton("Odblokuj ($X)")
        btn_unlock.clicked.connect(lambda: self.send_cmd("$X"))
        btn_focus = QPushButton("Celownik (1% mocy)")
        btn_focus.clicked.connect(lambda: self.send_cmd("M3 S10"))
        btn_off = QPushButton("Wyłącz laser (M5)")
        btn_off.clicked.connect(lambda: self.send_cmd("M5"))
        btn_home = QPushButton("Bazowanie ($H)")
        btn_home.clicked.connect(self.home_machine)
        aux_row.addWidget(btn_home)
        aux_row.addWidget(btn_unlock)
        aux_row.addWidget(btn_focus)
        aux_row.addWidget(btn_off)
        jog_layout.addLayout(aux_row)

        left_panel.addWidget(jog_group)

        # Grupa Generatora Napisów (wbudowany zamiast Painta!)
        text_group = QGroupBox("3. Szybki generator napisu")
        text_layout = QVBoxLayout(text_group)
        self.txt_engrave = QLineEdit("Please close door gently")
        text_layout.addWidget(QLabel("Tekst do wypalenia:"))
        text_layout.addWidget(self.txt_engrave)

        params_row = QHBoxLayout()
        params_row.addWidget(QLabel("Szer. [mm]:"))
        self.spin_width = QSpinBox()
        self.spin_width.setRange(20, 300)
        self.spin_width.setValue(180)
        params_row.addWidget(self.spin_width)

        params_row.addWidget(QLabel("Moc (0-1000):"))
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
        btn_start = QPushButton("▶ WYPAL NAPIS")
        btn_start.setStyleSheet("background-color: #c62828; color: white; font-weight: bold;")
        btn_start.clicked.connect(self.start_text_job)
        btn_stop = QPushButton("■ STOP")
        btn_stop.clicked.connect(self.emergency_stop)
        action_row.addWidget(btn_frame)
        action_row.addWidget(btn_start)
        action_row.addWidget(btn_stop)
        text_layout.addLayout(action_row)

        left_panel.addWidget(text_group)

        # Grupa Plików G-Code
        file_group = QGroupBox("4. Plik G-code")
        file_layout = QHBoxLayout(file_group)
        btn_load = QPushButton("Otwórz plik G-code")
        btn_load.clicked.connect(self.load_gcode_file)
        file_layout.addWidget(btn_load)
        left_panel.addWidget(file_group)
        main_layout.addLayout(left_panel, 1)

        # --- PRAWA KOLUMNA: Konsola GRBL i ręczne komendy ---
        right_panel = QVBoxLayout()
        self.lbl_status = QLabel("Status: Rozłączono")
        right_panel.addWidget(self.lbl_status)
        self.signals.status.connect(self.lbl_status.setText)

        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setStyleSheet("background-color: #1e1e1e; color: #00e676; font-family: monospace;")
        right_panel.addWidget(self.console)

        cmd_row = QHBoxLayout()
        self.txt_cmd = QLineEdit()
        self.txt_cmd.setPlaceholderText("Wpisz komendę GRBL (np. $$, $3=1, $30=1000)...")
        self.txt_cmd.returnPressed.connect(self.send_manual_cmd)
        btn_send = QPushButton("Wyślij")
        btn_send.clicked.connect(self.send_manual_cmd)
        cmd_row.addWidget(self.txt_cmd)
        cmd_row.addWidget(btn_send)
        right_panel.addLayout(cmd_row)

        main_layout.addLayout(right_panel, 1)

    def refresh_ports(self):
        self.cmb_ports.clear()
        for p in serial.tools.list_ports.comports():
            self.cmb_ports.addItem(p.device)

    def toggle_connection(self):
        if self.ser and self.ser.is_open:
            self.running_job = False
            self.ser.close()
            self.btn_connect.setText("Połącz")
            self.signals.status.emit("Status: Rozłączono")
            self.append_log("--- Rozłączono ---")
        else:
            port = self.cmb_ports.currentText()
            if not port:
                return
            try:
                self.ser = serial.Serial(port, 115200, timeout=1)
                time.sleep(2)
                self.ser.reset_input_buffer()
                self.btn_connect.setText("Rozłącz")
                self.signals.status.emit(f"Status: Połączono ({port})")
                self.append_log(f"--- Połączono z {port} ---")
                threading.Thread(target=self.read_serial_loop, daemon=True).start()
            except Exception as e:
                self.append_log(f"Błąd połączenia: {e}")

    def read_serial_loop(self):
        while self.ser and self.ser.is_open:
            try:
                if self.ser.in_waiting:
                    line = self.ser.readline().decode('utf-8', errors='ignore').strip()
                    if line:
                        self.signals.log.emit(f"< {line}")
                else:
                    time.sleep(0.01)
            except Exception:
                break

    def append_log(self, text):
        self.console.append(text)

    def send_cmd(self, cmd):
        if self.ser and self.ser.is_open:
            self.signals.log.emit(f"> {cmd}")
            self.ser.write((cmd + "\n").encode('utf-8'))

    def send_manual_cmd(self):
        cmd = self.txt_cmd.text().strip()
        if cmd:
            self.send_cmd(cmd)
            self.txt_cmd.clear()

    def jog(self, dx, dy):
        self.send_cmd(f"$J=G91 G21 X{dx} Y{dy} F3000")


    def home_machine(self):
        self.send_cmd("$H")

    def load_gcode_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Otwórz plik G-code", "", "G-code Files (*.gcode *.nc *.txt);;All Files (*)")
        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                self.append_log(f"--- Wczytano plik: {file_path} ({len(lines)} linii) ---")
                def run_job():
                    self.running_job = True
                    for line in lines:
                        if not self.running_job:
                            break
                        cmd = line.strip()
                        if cmd and not cmd.startswith(";"):
                            self.send_cmd(cmd)
                            time.sleep(0.01)
                    self.running_job = False
                threading.Thread(target=run_job, daemon=True).start()
            except Exception as e:
                self.append_log(f"Błąd wczytywania pliku: {e}")
    def emergency_stop(self):
        self.running_job = False
        if self.ser and self.ser.is_open:
            self.ser.write(b"\x18")  # Soft-reset GRBL (natychmiastowy stop lasera i silników)
            self.signals.log.emit("!!! ZATRZYMANIE AWARYJNE (CTRL-X) !!!")

    def generate_text_gcode(self):
        text = self.txt_engrave.text()
        target_w = float(self.spin_width.value())
        power = self.spin_power.value()
        speed = self.spin_speed.value()

        # Renderowanie tekstu na obrazek w pamięci i automatyczne przycięcie (Auto-Crop!)
        font = ImageFont.load_default(size=60)
        dummy = Image.new("L", (2000, 400), 255)
        draw = ImageDraw.Draw(dummy)
        bbox = draw.textbbox((0, 0), text, font=font)
        img = Image.new("L", (bbox[2] - bbox[0] + 10, bbox[3] - bbox[1] + 10), 255)
        draw = ImageDraw.Draw(img)
        draw.text((-bbox[0] + 5, -bbox[1] + 5), text, fill=0, font=font)

        w_px, h_px = img.size
        scale = target_w / w_px
        target_h = h_px * scale
        step_mm = 0.2  # Rozstaw linii 0.2 mm (5 linii/mm)

        gcode = ["G21", "G90", "M4 S0"]
        rows = int(target_h / step_mm)
        for r in range(rows):
            y_mm = round(r * step_mm, 2)
            # W obrazku Y=0 jest na górze, w CNC Y=0 jest na dole -> odwracamy wiersz
            py = int((rows - 1 - r) * (h_px / rows))
            py = max(0, min(h_px - 1, py))

            in_burn = False
            for px in range(w_px):
                pixel = img.getpixel((px, py))
                x_mm = round(px * scale, 2)
