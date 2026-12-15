import os
os.environ["QT_QPA_PLATFORM"] = "xcb"
os.environ["QT_QPA_PLATFORMTHEME"] = ""
os.environ["QT_STYLE_OVERRIDE"] = "Fusion"
os.environ["QT_NO_GLIB"] = "1"
os.environ["QT_QPA_PLATFORM"] = "xcb"
os.environ["QT_STYLE_OVERRIDE"] = "Fusion"
os.environ["QT_NO_GLIB"] = "1"
import sys, time, re, math, json, getpass, serial, serial.tools.list_ports
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QComboBox, QFontComboBox, QLabel, QLineEdit, QSpinBox, QTextEdit,
    QGroupBox, QFileDialog, QGraphicsView, QGraphicsScene,
    QGraphicsPathItem, QGraphicsRectItem, QGraphicsEllipseItem,
    QGraphicsLineItem, QGraphicsTextItem, QGraphicsPixmapItem, QGraphicsItem, QButtonGroup
)
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF
from PyQt6.QtGui import QTransform, QPainter, QPen, QBrush, QColor, QPainterPath, QFont, QPixmap, QImage

BED_W, BED_H = 400.0, 415.0

LANGS = {
    "EN": {
        "conn": "1. GRBL Board Connection (400x415 mm)", "ref": "Refresh", "con": "Connect", "dis": "Disconnect",
        "jog": "2. Manual Control (JOG)", "step": "Step [mm]:", "home": "Home ($H)", "zero": "ZERO (0,0)",
        "unl": "Unlock ($X)", "foc": "Focus (1%)", "off": "Laser Off (M5)",
        "job": "3. Laser Parameters & Start", "pwr": "Power (0-1000):", "spd": "Speed:",
        "frame": "Frame", "burn": "▶ ENGRAVE DRAWING", "pause": "❚❚ Pause", "res": "▶ Resume", "stop": "■ STOP",
        "send": "Send", "cmd_ph": "GRBL command (e.g. $$, $X, $H)...",
        "t_sel": "↖ Select / Move", "t_pen": "✎ Pencil (Paint)", "t_lin": "╱ Line", "t_rec": "▭ Rectangle",
        "t_cir": "◯ Circle", "t_sta": "☆ Star", "t_era": "⌫ Eraser", "t_txt": "T Add Text", "t_load": "📂 Load", "t_save": "💾 Save",
        "t_ctr": "⌖ Center", "t_undo": "↶ Undo", "t_del": "Delete Sel.", "t_clr": "Clear Canvas",
        "lang_btn": "Język: Polski (PL)"
    },
    "PL": {
        "conn": "1. Połączenie z płytą GRBL (400x415 mm)", "ref": "Odśwież", "con": "Połącz", "dis": "Rozłącz",
        "jog": "2. Sterowanie ręczne (JOG)", "step": "Krok [mm]:", "home": "Bazuj ($H)", "zero": "ZERO (0,0)",
        "unl": "Odblokuj ($X)", "foc": "Celownik (1%)", "off": "Wyłącz (M5)",
        "job": "3. Parametry lasera i start", "pwr": "Moc (0-1000):", "spd": "Prędkość:",
        "frame": "Obrys (Frame)", "burn": "▶ WYPAL RYSUNEK", "pause": "❚❚ Pauza", "res": "▶ Wznów", "stop": "■ STOP",
        "send": "Wyślij", "cmd_ph": "Komenda GRBL (np. $$, $X, $H)...",
        "t_sel": "↖ Zaznacz / Przesuń", "t_pen": "✎ Ołówek (Paint)", "t_lin": "╱ Linia", "t_rec": "▭ Prostokąt",
        "t_cir": "◯ Koło", "t_sta": "☆ Gwiazda", "t_era": "⌫ Gumka", "t_txt": "T Dodaj Tekst", "t_load": "📂 Wczytaj", "t_save": "💾 Zapisz",
        "t_ctr": "⌖ Wyśrodkuj", "t_undo": "↶ Cofnij", "t_del": "Usuń zazn.", "t_clr": "Wyczyść kartkę",
        "lang_btn": "Language: English (EN)"
    }
}

class PaintCanvasView(QGraphicsView):
    def __init__(self):
        super().__init__()
        self.scene = QGraphicsScene(0, 0, BED_W, BED_H)
        self.setScene(self.scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setBackgroundBrush(QBrush(QColor("#eeeeee")))
        self.scale(1.6, 1.6)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.tool = "pencil"
        self.drawing = False
        self.start_pt = QPointF()
        self.cur_item = None
        self.cur_path = None
        self.laser_marker = None
        self.active_handle = None
        self.resize_target = None
        self.resize_start_pos = QPointF()
        self.resize_orig_rect = QRectF()
        self.resize_orig_scale_x = 1.0
        self.resize_orig_scale_y = 1.0
        self.scene.selectionChanged.connect(self.on_selection_changed)
        self.draw_grid()

    def get_handles(self, item):
        br = item.sceneBoundingRect()
        cx, cy = br.center().x(), br.center().y()
        return {
            "tl": QPointF(br.left(), br.top()), "tm": QPointF(cx, br.top()),
            "tr": QPointF(br.right(), br.top()), "mr": QPointF(br.right(), cy),
            "br": QPointF(br.right(), br.bottom()), "bm": QPointF(cx, br.bottom()),
            "bl": QPointF(br.left(), br.bottom()), "ml": QPointF(br.left(), cy),
        }

    def on_selection_changed(self):
        for it in self.scene.items():
            if it.data(0) != "user_shape":
                continue
            sel = it.isSelected()
            if hasattr(it, "setPen"):
                pen = it.pen()
                pen.setColor(QColor("#ff6d00") if sel else QColor("#d32f2f"))
                pen.setWidthF(2.2 if sel else 1.5)
                it.setPen(pen)
            elif isinstance(it, QGraphicsTextItem):
                it.setDefaultTextColor(QColor("#0066ff") if sel else QColor("#000000"))
        self.viewport().update()

    def drawForeground(self, painter, rect):
        super().drawForeground(painter, rect)
        sel = [it for it in self.scene.selectedItems() if it.data(0) == "user_shape"]
        if not sel:
            return
        it = sel[0]
        br = it.sceneBoundingRect()
        painter.save()
        painter.setPen(QPen(QColor("#0066ff"), 0.8, Qt.PenStyle.DashLine))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(br)
        painter.setPen(QPen(QColor("#003399"), 0.7))
        painter.setBrush(QBrush(QColor("#00e5ff")))
        hs = 4.5
        for pt in self.get_handles(it).values():
            painter.drawRect(QRectF(pt.x() - hs/2, pt.y() - hs/2, hs, hs))
        painter.restore()

    def draw_grid(self):
        self.scene.clear()
        bed = QGraphicsRectItem(0, 0, BED_W, BED_H)
        bed.setBrush(QBrush(QColor("#ffffff")))
        bed.setPen(QPen(QColor("#222222"), 1.2))
        bed.setZValue(-10); bed.setData(0, "grid")
        self.scene.addItem(bed)
        p_min, p_maj = QPen(QColor("#e0e0e0"), 0.4), QPen(QColor("#bdbdbd"), 0.8)
        for x in range(0, int(BED_W) + 1, 10):
            l = QGraphicsLineItem(x, 0, x, BED_H); l.setPen(p_maj if x % 50 == 0 else p_min); l.setZValue(-9); l.setData(0, "grid"); self.scene.addItem(l)
        for y in range(0, int(BED_H) + 1, 10):
            l = QGraphicsLineItem(0, y, BED_W, y); l.setPen(p_maj if y % 50 == 0 else p_min); l.setZValue(-9); l.setData(0, "grid"); self.scene.addItem(l)
        # Cyfry podziałki milimetrowej co 50 mm (X u dołu: 0..400, Y po lewej: 0..400 od dołu)
        num_font = QFont("Sans", 7)
        for x in range(0, int(BED_W) + 1, 50):
            tx = QGraphicsTextItem(str(x))
            tx.setFont(num_font)
            tx.setDefaultTextColor(QColor("#333333"))
            tx.setPos(x - 6, BED_H + 1)
            tx.setZValue(-8)
            tx.setData(0, "grid")
            self.scene.addItem(tx)
        for y in range(0, int(BED_H) + 1, 50):
            ty = QGraphicsTextItem(str(y))
            ty.setFont(num_font)
            ty.setDefaultTextColor(QColor("#333333"))
            ty.setPos(-24, (BED_H - y) - 8)
            ty.setZValue(-8)
            ty.setData(0, "grid")
            self.scene.addItem(ty)
        self.scene.setSceneRect(-28, -10, BED_W + 38, BED_H + 30)

        self.laser_marker = QGraphicsEllipseItem(-4, BED_H - 4, 8, 8)
        self.laser_marker.setBrush(QBrush(QColor("#00c853"))); self.laser_marker.setPen(QPen(QColor("#1b5e20"), 1.0)); self.laser_marker.setZValue(50); self.laser_marker.setData(0, "grid")
        self.scene.addItem(self.laser_marker)

    def update_laser_pos(self, lx, ly):
        if self.laser_marker:
            self.laser_marker.setRect(lx - 4, (BED_H - ly) - 4, 8, 8)

    def contextMenuEvent(self, event):
        from PyQt6.QtWidgets import QMenu
        for it in self.items(event.pos()):
            if it.data(0) == "user_shape":
                self.scene.clearSelection()
                it.setSelected(True)
                break
        menu = QMenu()
        act_ctr = menu.addAction("⌖ Wyśrodkuj obiekt / Center")
        act_320 = menu.addAction("↔ Ustaw szerokość 320 mm / Set 320 mm")
        act_del = menu.addAction("🗑 Usuń zaznaczony / Delete")
        action = menu.exec(event.globalPos())
        if action == act_ctr and hasattr(self.window(), "center_items"):
            self.window().center_items()
        elif action == act_320 and hasattr(self.window(), "spin_img_w"):
            self.window().spin_img_w.setValue(320)
            self.window().resize_selected_image()
        elif action == act_del and hasattr(self.window(), "delete_selected"):
            self.window().delete_selected()

    def wheelEvent(self, event):
        f = 1.15 if event.angleDelta().y() > 0 else 0.87
        self.scale(f, f)

    def make_selectable(self, item):
        item.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable | QGraphicsItem.GraphicsItemFlag.ItemIsMovable)
        item.setData(0, "user_shape")

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self.tool == "select":
            super().mousePressEvent(event); return
        pt = self.mapToScene(event.pos())
        x, y = max(0.0, min(BED_W, round(pt.x(), 1))), max(0.0, min(BED_H, round(pt.y(), 1)))
        if self.tool == "eraser":
            for it in self.items(event.pos()):
                if it.data(0) == "user_shape": self.scene.removeItem(it)
            self.drawing = True; return
        self.drawing = True; self.start_pt = QPointF(x, y)
        pen = QPen(QColor("#d32f2f"), 1.5)
        if self.tool == "pencil":
            self.cur_path = QPainterPath(self.start_pt); self.cur_item = QGraphicsPathItem(self.cur_path)
        elif self.tool == "line":
            self.cur_item = QGraphicsLineItem(x, y, x, y)
        elif self.tool == "rect":
            self.cur_item = QGraphicsRectItem(x, y, 1, 1)
        elif self.tool == "circle":
            self.cur_item = QGraphicsEllipseItem(x, y, 1, 1)
        elif self.tool == "star":
            self.cur_item = QGraphicsPathItem()
        if self.cur_item:
            self.cur_item.setPen(pen); self.make_selectable(self.cur_item); self.scene.addItem(self.cur_item)

    def mouseMoveEvent(self, event):
        if self.tool == "select" or not self.drawing:
            super().mouseMoveEvent(event); return
        pt = self.mapToScene(event.pos())
        x, y = max(0.0, min(BED_W, round(pt.x(), 1))), max(0.0, min(BED_H, round(pt.y(), 1)))
        if self.tool == "eraser":
            for it in self.items(event.pos()):
                if it.data(0) == "user_shape": self.scene.removeItem(it)
            return
        x0, y0 = self.start_pt.x(), self.start_pt.y()
        if self.tool == "pencil" and self.cur_path:
            self.cur_path.lineTo(x, y); self.cur_item.setPath(self.cur_path)
        elif self.tool == "line" and self.cur_item:
            self.cur_item.setLine(x0, y0, x, y)
        elif self.tool in ("rect", "circle") and self.cur_item:
            self.cur_item.setRect(min(x0, x), min(y0, y), abs(x - x0), abs(y - y0))
        elif self.tool == "star" and self.cur_item:
            ro = math.hypot(x - x0, y - y0); ri = ro * 0.4; path = QPainterPath()
            for i in range(11):
                r = ro if i % 2 == 0 else ri; a = -math.pi / 2 + i * math.pi / 5
                px, py = x0 + r * math.cos(a), y0 + r * math.sin(a)
                if i == 0: path.moveTo(px, py)
                else: path.lineTo(px, py)
            self.cur_item.setPath(path)

    def mouseReleaseEvent(self, event):
        if self.tool == "select": super().mouseReleaseEvent(event); return
        self.drawing = False; self.cur_item = None; self.cur_path = None

    def export_to_gcode(self, power, speed):
        gcode = ["G21", "G90", "M4 S0"]

        # 1. NAJPIERW WYPEŁNIAMY TYLKO TEKST I OBRAZKI (1:1 z ekranu)
        hidden = []
        has_raster = False
        for it in self.scene.items():
            if it.isVisible():
                if it.data(0) == "user_shape" and isinstance(it, (QGraphicsTextItem, QGraphicsPixmapItem)):
                    has_raster = True
                else:
                    it.setVisible(False)
                    hidden.append(it)
        self.scene.clearSelection()

        if has_raster:
            ppm = 4.0
            w_px, h_px = int(round(BED_W * ppm)), int(round(BED_H * ppm))
            qimg = QImage(w_px, h_px, QImage.Format.Format_Grayscale8)
            qimg.fill(255)
            painter = QPainter(qimg)
            self.scene.render(painter, QRectF(0, 0, w_px, h_px), QRectF(0, 0, BED_W, BED_H))
            painter.end()

            ptr = qimg.bits()
            ptr.setsize(qimg.sizeInBytes())
            arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h_px, qimg.bytesPerLine()))[:, :w_px]

            for row in range(h_px):
                black = np.where(arr[row] < 235)[0]
                if len(black) == 0:
                    continue
                splits = np.where(np.diff(black) > 1)[0] + 1
                segs = np.split(black, splits)
                if row % 2 == 1:
                    segs = segs[::-1]
                y_cnc = round(max(0.0, min(BED_H, BED_H - (row / ppm))), 2)
                for seg in segs:
                    c0, c1 = (seg[0], seg[-1]) if row % 2 == 0 else (seg[-1], seg[0])
                    x0 = round(max(0.0, min(BED_W, c0 / ppm)), 2)
                    x1 = round(max(0.0, min(BED_W, c1 / ppm)), 2)
                    gcode.append(f"G0 X{x0} Y{y_cnc} S0")
                    gcode.append(f"G1 X{x1} Y{y_cnc} S{power} F{speed}")

        for it in hidden:
            it.setVisible(True)

        # 2. POTEM JEDZIEMY WEKTOROWO DOOKOŁA RAMKI I KSZTAŁTÓW (bez małych śmieci < 2 mm)
        for it in reversed(self.scene.items()):
            if it.data(0) != "user_shape" or isinstance(it, (QGraphicsTextItem, QGraphicsPixmapItem)):
                continue
            br = it.sceneBoundingRect()
            if br.width() < 2.0 and br.height() < 2.0:
                continue
            p_off = it.scenePos()
            pts = []
            if isinstance(it, QGraphicsRectItem):
                r = it.rect()
                x0, y0 = r.left() + p_off.x(), r.top() + p_off.y()
                x1, y1 = r.right() + p_off.x(), r.bottom() + p_off.y()
                pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
            elif isinstance(it, QGraphicsLineItem):
                l = it.line()
                pts = [(l.x1() + p_off.x(), l.y1() + p_off.y()), (l.x2() + p_off.x(), l.y2() + p_off.y())]
            elif isinstance(it, QGraphicsEllipseItem):
                cx, cy = br.center().x(), br.center().y()
                rx, ry = br.width() / 2.0, br.height() / 2.0
                pts = [(cx + rx * math.cos(a), cy + ry * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 64)]
            elif isinstance(it, QGraphicsPathItem):
                poly = it.sceneTransform().map(it.path().toFillPolygon())
                pts = [(pt.x(), pt.y()) for pt in poly]

            if len(pts) > 1:
                x0 = round(max(0.0, min(BED_W, pts[0][0])), 2)
                y0 = round(max(0.0, min(BED_H, BED_H - pts[0][1])), 2)
                gcode.append(f"G0 X{x0} Y{y0} S0")
                for px, py in pts[1:]:
                    cx = round(max(0.0, min(BED_W, px)), 2)
                    cy = round(max(0.0, min(BED_H, BED_H - py)), 2)
                    gcode.append(f"G1 X{cx} Y{cy} S{power} F{speed}")

        gcode.extend(["M5", "G0 X0 Y0"])
        return gcode

class NobaraPaintLaser(QMainWindow):
    def __init__(self):
        super().__init__()
        self.lang = "EN"
        self.setWindowTitle("NobaraLaser Paint & CAD v2.5 (400x415 mm)")
        self.ser = None; self.job_lines = []; self.job_idx = 0; self.waiting_ok = False
        self.cur_x, self.cur_y = 0.0, 0.0
        self.init_ui(); self.refresh_ports()
        self.rx_timer = QTimer(self); self.rx_timer.timeout.connect(self.poll_serial); self.rx_timer.start(25)
        self.job_timer = QTimer(self); self.job_timer.timeout.connect(self.step_job)

    def init_ui(self):
        central = QWidget(); self.setCentralWidget(central); main_lay = QHBoxLayout(central)
        left = QVBoxLayout()
        self.btn_lang = QPushButton(LANGS[self.lang]["lang_btn"]); self.btn_lang.clicked.connect(self.toggle_lang); left.addWidget(self.btn_lang); self.btn_lang.hide()

        self.conn_box = QGroupBox(LANGS[self.lang]["conn"]); c_lay = QHBoxLayout(self.conn_box)
        self.cmb_ports = QComboBox()
        self.btn_ref = QPushButton(LANGS[self.lang]["ref"]); self.btn_ref.clicked.connect(self.refresh_ports)
        self.btn_conn = QPushButton(LANGS[self.lang]["con"]); self.btn_conn.clicked.connect(self.toggle_conn)
        c_lay.addWidget(self.cmb_ports); c_lay.addWidget(self.btn_ref); c_lay.addWidget(self.btn_conn); left.addWidget(self.conn_box)

        self.jog_box = QGroupBox(LANGS[self.lang]["jog"]); j_lay = QVBoxLayout(self.jog_box)
        self.lbl_dro = QLabel("X: 000.00 mm | Y: 000.00 mm")
        self.lbl_dro.setStyleSheet("background:#111; color:#00e676; font-size:16px; font-weight:bold; font-family:monospace; padding:6px;"); j_lay.addWidget(self.lbl_dro)
        s_row = QHBoxLayout(); self.lbl_step = QLabel(LANGS[self.lang]["step"]); s_row.addWidget(self.lbl_step)
        self.spin_step = QSpinBox(); self.spin_step.setRange(1, 100); self.spin_step.setValue(10); s_row.addWidget(self.spin_step); j_lay.addLayout(s_row)
        b_up = QPushButton("▲ Y+"); b_up.clicked.connect(lambda: self.jog(0, self.spin_step.value())); j_lay.addWidget(b_up)
        m_row = QHBoxLayout()
        self.b_home = QPushButton(LANGS[self.lang]["home"]); self.b_home.clicked.connect(lambda: self.send_cmd("$H"))
        b_left = QPushButton("◄ X-"); b_left.clicked.connect(lambda: self.jog(-self.spin_step.value(), 0))
        b_zero = QPushButton("ZERO (0,0)"); b_zero.setStyleSheet("background:#2e7d32; color:white; font-weight:bold;"); b_zero.clicked.connect(self.zero_pos)
        b_right = QPushButton("X+ ►"); b_right.clicked.connect(lambda: self.jog(self.spin_step.value(), 0))
        m_row.addWidget(self.b_home); m_row.addWidget(b_left); m_row.addWidget(b_zero); m_row.addWidget(b_right); j_lay.addLayout(m_row)
        b_dn = QPushButton("▼ Y-"); b_dn.clicked.connect(lambda: self.jog(0, -self.spin_step.value())); j_lay.addWidget(b_dn)
        a_row = QHBoxLayout()
        self.b_unl = QPushButton(LANGS[self.lang]["unl"]); self.b_unl.setStyleSheet("background:#ef6c00; color:white;"); self.b_unl.clicked.connect(lambda: self.send_cmd("$X"))
        self.b_foc = QPushButton(LANGS[self.lang]["foc"]); self.b_foc.clicked.connect(lambda: self.send_cmd("M3 S10"))
        self.b_off = QPushButton(LANGS[self.lang]["off"]); self.b_off.clicked.connect(lambda: self.send_cmd("M5"))
        a_row.addWidget(self.b_unl); a_row.addWidget(self.b_foc); a_row.addWidget(self.b_off); j_lay.addLayout(a_row); left.addWidget(self.jog_box)

        self.job_box = QGroupBox(LANGS[self.lang]["job"]); jb_lay = QVBoxLayout(self.job_box)
        p_row = QHBoxLayout()
        self.lbl_pwr = QLabel(LANGS[self.lang]["pwr"]); p_row.addWidget(self.lbl_pwr)
        self.spin_pwr = QSpinBox(); self.spin_pwr.setRange(1, 1000); self.spin_pwr.setValue(350); p_row.addWidget(self.spin_pwr)
        self.lbl_spd = QLabel(LANGS[self.lang]["spd"]); p_row.addWidget(self.lbl_spd)
        self.spin_spd = QSpinBox(); self.spin_spd.setRange(100, 10000); self.spin_spd.setValue(3000); p_row.addWidget(self.spin_spd); jb_lay.addLayout(p_row)
        act_row = QHBoxLayout()
        self.b_frm = QPushButton(LANGS[self.lang]["frame"]); self.b_frm.clicked.connect(self.run_frame)
        self.b_burn = QPushButton(LANGS[self.lang]["burn"]); self.b_burn.setStyleSheet("background:#c62828; color:white; font-weight:bold; padding:8px;"); self.b_burn.clicked.connect(self.start_burn)
        self.b_pause = QPushButton(LANGS[self.lang]["pause"]); self.b_pause.clicked.connect(self.pause_job)
        self.b_res = QPushButton(LANGS[self.lang]["res"]); self.b_res.clicked.connect(self.resume_job)
        self.b_stop = QPushButton(LANGS[self.lang]["stop"]); self.b_stop.clicked.connect(self.stop_job)
        act_row.addWidget(self.b_frm); act_row.addWidget(self.b_burn); act_row.addWidget(self.b_pause); act_row.addWidget(self.b_res); act_row.addWidget(self.b_stop); jb_lay.addLayout(act_row); left.addWidget(self.job_box)

        cmd_row = QHBoxLayout()
        self.txt_cmd = QLineEdit(); self.txt_cmd.setPlaceholderText(LANGS[self.lang]["cmd_ph"]); self.txt_cmd.returnPressed.connect(lambda: (self.send_cmd(self.txt_cmd.text().strip()), self.txt_cmd.clear()))
        self.btn_send = QPushButton(LANGS[self.lang]["send"]); self.btn_send.clicked.connect(lambda: (self.send_cmd(self.txt_cmd.text().strip()), self.txt_cmd.clear()))
        cmd_row.addWidget(self.txt_cmd); cmd_row.addWidget(self.btn_send); left.addLayout(cmd_row)

        self.console = QTextEdit(); self.console.setReadOnly(True); self.console.setStyleSheet("background:#111; color:#00e676; font-family:monospace;"); left.addWidget(self.console)
        main_lay.addLayout(left, 1)

        right = QVBoxLayout(); toolbar = QHBoxLayout(); toolbar2 = QHBoxLayout(); self.grp_tools = QButtonGroup(self); self.tool_btns = {}
        for tid, key in [("select", "t_sel"), ("pencil", "t_pen"), ("line", "t_lin"), ("rect", "t_rec"), ("circle", "t_cir"), ("star", "t_sta"), ("eraser", "t_era")]:
            btn = QPushButton(LANGS[self.lang][key]); btn.setCheckable(True)
            if tid == "pencil": btn.setChecked(True)

            btn.clicked.connect(lambda checked, m=tid: self.set_tool(m)); self.grp_tools.addButton(btn); toolbar.addWidget(btn); self.tool_btns[key] = btn
        self.b_load = QPushButton(LANGS[self.lang]["t_load"]); self.b_load.clicked.connect(self.load_file_item); toolbar2.addWidget(self.b_load)
        self.b_save = QPushButton(LANGS[self.lang]["t_save"]); self.b_save.clicked.connect(self.save_gcode_file); toolbar2.addWidget(self.b_save)
        self.b_txt = QPushButton(LANGS[self.lang]["t_txt"]); self.b_txt.clicked.connect(self.add_text_item); toolbar2.addWidget(self.b_txt)
        self.cmb_font = QFontComboBox()
        self.cmb_font.setMaximumWidth(150)
        self.cmb_font.currentFontChanged.connect(self.update_selected_font)
        toolbar2.addWidget(self.cmb_font)
        self.spin_fsize = QSpinBox()
        self.spin_fsize.setRange(8, 120)
        self.spin_fsize.setValue(24)
        self.spin_fsize.valueChanged.connect(self.update_selected_font)
        toolbar2.addWidget(self.spin_fsize)
        self.b_ctr = QPushButton(LANGS[self.lang]["t_ctr"]); self.b_ctr.clicked.connect(self.center_all); toolbar2.addWidget(self.b_ctr)
        self.b_undo = QPushButton(LANGS[self.lang]["t_undo"]); self.b_undo.clicked.connect(self.undo_last_item); toolbar2.addWidget(self.b_undo)
        self.b_del = QPushButton(LANGS[self.lang]["t_del"]); self.b_del.clicked.connect(self.delete_selected); toolbar2.addWidget(self.b_del)
        self.b_clr = QPushButton(LANGS[self.lang]["t_clr"]); self.b_clr.clicked.connect(lambda: self.canvas.draw_grid()); toolbar2.addWidget(self.b_clr)
        right.addLayout(toolbar)
        right.addLayout(toolbar2)
        b_big = QPushButton("+10%")
        b_big.clicked.connect(lambda: self.scale_img_by(1.1))
        toolbar.addWidget(b_big)
        b_sml = QPushButton("-10%")
        b_sml.clicked.connect(lambda: self.scale_img_by(0.9))
        toolbar.addWidget(b_sml)
        self.canvas = PaintCanvasView(); right.addWidget(self.canvas)
        main_lay.addLayout(right, 3)

    def toggle_lang(self):
        self.lang = "EN" if self.lang == "PL" else "PL"; L = LANGS[self.lang]
        self.btn_lang.setText(L["lang_btn"]); self.conn_box.setTitle(L["conn"]); self.btn_ref.setText(L["ref"])
        self.btn_conn.setText(L["dis"] if (self.ser and self.ser.is_open) else L["con"])
        self.jog_box.setTitle(L["jog"]); self.lbl_step.setText(L["step"]); self.b_home.setText(L["home"]); self.b_unl.setText(L["unl"]); self.b_foc.setText(L["foc"]); self.b_off.setText(L["off"])
        self.job_box.setTitle(L["job"]); self.lbl_pwr.setText(L["pwr"]); self.lbl_spd.setText(L["spd"]); self.b_frm.setText(L["frame"]); self.b_burn.setText(L["burn"]); self.b_pause.setText(L["pause"]); self.b_res.setText(L["res"]); self.b_stop.setText(L["stop"])
        self.btn_send.setText(L["send"]); self.txt_cmd.setPlaceholderText(L["cmd_ph"])
        for k, b in self.tool_btns.items(): b.setText(L[k])
        self.b_load.setText(L["t_load"]); self.b_save.setText(L["t_save"]); self.b_txt.setText(L["t_txt"]); self.b_ctr.setText(L["t_ctr"]); self.b_undo.setText(L["t_undo"]); self.b_del.setText(L["t_del"]); self.b_clr.setText(L["t_clr"])

        toolbar.addWidget(QLabel("Szer. [mm]:"))
        self.spin_img_w = QSpinBox()
        self.spin_img_w.setRange(10, 400)
        self.spin_img_w.setValue(320)
        self.spin_img_w.valueChanged.connect(self.resize_selected_image)
        toolbar.addWidget(self.spin_img_w)
    def set_tool(self, mode):
        self.canvas.tool = mode
        self.canvas.setDragMode(QGraphicsView.DragMode.RubberBandDrag if mode == "select" else QGraphicsView.DragMode.NoDrag)

    def save_gcode_file(self):
        lines = self.canvas.export_to_gcode(self.spin_pwr.value(), self.spin_spd.value())
        if len(lines) <= 5:
            self.console.append("(!) Brak obiektów na kartce do zapisania.")
            return
        user = getpass.getuser()
        default_dir = os.path.expanduser("~")
        for base in [f"/run/media/{user}", f"/media/{user}", "/media"]:
            if os.path.isdir(base):
                subs = [os.path.join(base, d) for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))]
                if subs:
                    default_dir = subs[0]
                    break
        path, _ = safe_save_file_dialog(self, "Zapisz projekt i G-code", os.path.join(default_dir, "projekt_laser.gcode", options=QFileDialog.Option.DontUseNativeDialog), "Projekt + G-code (*.gcode *.json)")
        if not path:
            return
        base_path = os.path.splitext(path)[0]
        gcode_path = base_path + ".gcode"
        json_path = base_path + ".json"

        with open(gcode_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

        proj_data = []
        for it in reversed(self.canvas.scene.items()):
            if it.data(0) != "user_shape":
                continue
            ox, oy = it.scenePos().x(), it.scenePos().y()
            if isinstance(it, QGraphicsTextItem):
                proj_data.append({"type": "text", "text": it.toPlainText(), "x": ox, "y": oy, "family": it.font().family(), "size": it.font().pointSize()})
            elif isinstance(it, QGraphicsRectItem):
                r = it.rect()
                proj_data.append({"type": "rect", "x": r.left() + ox, "y": r.top() + oy, "w": r.width(), "h": r.height()})
            elif isinstance(it, QGraphicsEllipseItem):
                r = it.rect()
                proj_data.append({"type": "circle", "x": r.left() + ox, "y": r.top() + oy, "w": r.width(), "h": r.height()})
            elif isinstance(it, QGraphicsLineItem):
                l = it.line()
                proj_data.append({"type": "line", "x1": l.x1() + ox, "y1": l.y1() + oy, "x2": l.x2() + ox, "y2": l.y2() + oy})
            elif isinstance(it, QGraphicsPathItem):
                poly = [(p.x() + ox, p.y() + oy) for p in it.path().toFillPolygon()]
                proj_data.append({"type": "path", "pts": poly})

        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(proj_data, f, ensure_ascii=False, indent=2)

        self.console.append(f"--- Zapisano G-code ({os.path.basename(gcode_path)}) oraz projekt ({os.path.basename(json_path)}) ---")

    def load_file_item(self):
        path, _ = safe_open_file_dialog(self, "Wczytaj projekt, obraz lub G-code", "", "Wszystkie obsługiwane (*.json *.gcode *.nc *.png *.jpg *.jpeg *.bmp, options=QFileDialog.Option.DontUseNativeDialog);;Wszystkie (*)")
        if not path:
            return
        ext = os.path.splitext(path)[1].lower()
        pen = QPen(QColor("#d32f2f"), 1.5)

        if ext == ".json" or (ext == ".gcode" and os.path.exists(os.path.splitext(path)[0] + ".json")):
            jpath = path if ext == ".json" else os.path.splitext(path)[0] + ".json"
            with open(jpath, "r", encoding="utf-8") as f:
                proj_data = json.load(f)
            self.canvas.draw_grid()
            for obj in proj_data:
                t_obj = obj.get("type")
                it = None
                if t_obj == "text":
                    it = QGraphicsTextItem(obj["text"])
                    it.setFont(QFont(obj.get("family", "Sans"), obj.get("size", 24), QFont.Weight.Bold))
                    it.setDefaultTextColor(QColor("#000000"))
                    it.setPos(obj["x"], obj["y"])
                    it.setTextInteractionFlags(Qt.TextInteractionFlag.TextEditorInteraction)
                elif t_obj == "rect":
                    it = QGraphicsRectItem(obj["x"], obj["y"], obj["w"], obj["h"]); it.setPen(pen)
                elif t_obj == "circle":
                    it = QGraphicsEllipseItem(obj["x"], obj["y"], obj["w"], obj["h"]); it.setPen(pen)
                elif t_obj == "line":
                    it = QGraphicsLineItem(obj["x1"], obj["y1"], obj["x2"], obj["y2"]); it.setPen(pen)
                elif t_obj == "path" and len(obj.get("pts", [])) > 1:
                    pth = QPainterPath(QPointF(*obj["pts"][0]))
                    for px, py in obj["pts"][1:]: pth.lineTo(px, py)
                    it = QGraphicsPathItem(pth); it.setPen(pen)
                if it is not None:
                    self.canvas.make_selectable(it)
                    if t_obj == "text":
                        it.setFlags(it.flags() | QGraphicsItem.GraphicsItemFlag.ItemIsFocusable)
                    self.canvas.scene.addItem(it)
            self.set_tool("select")
            self.console.append(f"--- Wczytano edytowalny projekt na plan: {os.path.basename(jpath)} ---")

        elif ext in (".gcode", ".nc", ".txt"):
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                self.job_lines = [l.strip() for l in f if l.strip() and not l.strip().startswith(";")]
            self.canvas.draw_grid()
            cx, cy = 0.0, 0.0
            pth = QPainterPath()
            for gl in self.job_lines:
                if gl.startswith(("G0 ", "G1 ")):
                    nx, ny = cx, cy
                    for part in gl.split():
                        if part.startswith("X"): nx = float(part[1:])
                        elif part.startswith("Y"): ny = float(part[1:])
                    if gl.startswith("G1 "):
                        pth.moveTo(cx, BED_H - cy)
                        pth.lineTo(nx, BED_H - ny)
                    cx, cy = nx, ny
            it = QGraphicsPathItem(pth)
            it.setPen(QPen(QColor("#d32f2f"), 1.0))
            self.canvas.make_selectable(it)
            self.canvas.scene.addItem(it)
            self.set_tool("select")
            self.console.append(f"--- Wczytano i narysowano G-code na planie: {os.path.basename(path)} ({len(self.job_lines)} linii) ---")

        else:
            img = Image.open(path).convert("L")
            bbox = Image.eval(img, lambda p: 255 if p < 230 else 0).getbbox()
            if bbox: img = img.crop(bbox)
            w, h = img.size
            new_w = 100
            new_h = max(10, int(round(h * (new_w / float(w)))))
            img_scaled = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            tmp_png = "/tmp/nobara_loaded_preview.png"
            img_scaled.save(tmp_png)
            _orig_pm = QPixmap(path)
            pi = QGraphicsPixmapItem(_orig_pm)
            if _orig_pm.width() > 0: pi.setScale(320.0 / _orig_pm.width())
            pi.setTransformationMode(Qt.TransformationMode.FastTransformation)
            
            pi.setPos(150, 150)
            self.canvas.make_selectable(pi)
            pi.setData(1, img)
            self.canvas.scene.addItem(pi)
            self.set_tool("select")
            self.console.append(f"--- Dodano obraz na plan: {os.path.basename(path)} ---")

    def update_selected_font(self):
        f = QFont(self.cmb_font.currentFont().family(), self.spin_fsize.value(), QFont.Weight.Bold)
        targets = [it for it in self.canvas.scene.selectedItems() if isinstance(it, QGraphicsTextItem)]
        if not targets:
            foc = self.canvas.scene.focusItem()
            if isinstance(foc, QGraphicsTextItem):
                targets = [foc]
        if not targets:
            all_txt = [it for it in self.canvas.scene.items() if isinstance(it, QGraphicsTextItem)]
            if all_txt:
                targets = [all_txt[0]]
        for it in targets:
            it.setFont(f)

    def add_text_item(self):
        f = QFont(self.cmb_font.currentFont().family(), self.spin_fsize.value(), QFont.Weight.Bold)
        ti = QGraphicsTextItem("Foundry Street\nRollers Arms"); ti.setFont(f); ti.setDefaultTextColor(QColor("#000000"))
        ti.setPos(100, 170); ti.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable | QGraphicsItem.GraphicsItemFlag.ItemIsMovable | QGraphicsItem.GraphicsItemFlag.ItemIsFocusable)
        ti.setTextInteractionFlags(Qt.TextInteractionFlag.TextEditorInteraction); ti.setData(0, "user_shape"); self.canvas.scene.clearSelection(); ti.setSelected(True); self.canvas.scene.addItem(ti); self.set_tool("select")

    def center_all(self):
        items = [it for it in self.canvas.scene.items() if it.data(0) == "user_shape"]
        if not items: return
        rect = items[0].sceneBoundingRect()
        for it in items[1:]: rect = rect.united(it.sceneBoundingRect())
        dx, dy = (BED_W / 2.0) - rect.center().x(), (BED_H / 2.0) - rect.center().y()
        for it in items: it.moveBy(dx, dy)

    def undo_last_item(self):
        for it in self.canvas.scene.items():
            if it.data(0) == "user_shape":
                self.canvas.scene.removeItem(it)
                break

    def resize_selected_image(self):
        sel = [it for it in self.canvas.scene.selectedItems() if isinstance(it, QGraphicsPixmapItem)]
        if not sel:
            sel = [it for it in self.canvas.scene.items() if isinstance(it, QGraphicsPixmapItem)]
        if not sel:
            return
        it = sel[0]
        

    def delete_selected(self):
        for it in self.canvas.scene.selectedItems():
            if it.data(0) == "user_shape": self.canvas.scene.removeItem(it)

    def scale_img_by(self, factor):
        for it in self.canvas.scene.selectedItems() or [i for i in self.canvas.scene.items() if i.data(0) == "user_shape"]:
            c0 = it.sceneBoundingRect().center()
            tr = it.transform()
            tr.scale(factor, factor)
            it.setTransform(tr)
            c1 = it.sceneBoundingRect().center()
            it.moveBy(c0.x() - c1.x(), c0.y() - c1.y())

    def apply_round_corners(self):
        rad = float(self.spin_radius.value())
        for it in self.canvas.scene.selectedItems():
            if it.data(1) == "rounded_rect" and isinstance(it, QGraphicsPathItem):
                base_r = it.data(2)
                if isinstance(base_r, QRectF):
                    rc = min(rad, base_r.width() / 2.0, base_r.height() / 2.0)
                    pth = QPainterPath(); pth.addRoundedRect(base_r, rc, rc); it.setPath(pth)

    def refresh_ports(self):
        self.cmb_ports.clear()
        for p in [x for x in serial.tools.list_ports.comports() if "USB" in x.device or "ACM" in x.device]: self.cmb_ports.addItem(p.device)

    def toggle_conn(self):
        if self.ser and self.ser.is_open:
            self.job_timer.stop(); self.ser.close(); self.ser = None; self.btn_conn.setText(LANGS[self.lang]["con"])
        else:
            port = self.cmb_ports.currentText()
            if not port: return
            try:
                self.ser = serial.Serial()
                self.ser.port = port
                self.ser.baudrate = 115200
                self.ser.timeout = 0.05
                self.ser.dtr = True
                self.ser.rts = False
                self.ser.open()
                time.sleep(0.2)
                self.ser.write(b"\r\n\r\n"); self.btn_conn.setText(LANGS[self.lang]["dis"]); self.console.append(f"Połączono z {port}")
            except Exception as e: self.console.append(f"Błąd: {e}")

    def send_cmd(self, cmd):
        if not cmd: return
        if cmd.startswith(("G0 ", "G1 ")):
            safe = []
            for pt in cmd.split():
                if pt.startswith("X"): safe.append(f"X{round(max(0.0, min(BED_W, float(pt[1:]))), 2)}")
                elif pt.startswith("Y"): safe.append(f"Y{round(max(0.0, min(BED_H, float(pt[1:]))), 2)}")
                else: safe.append(pt)
            cmd = " ".join(safe)
        if self.ser and self.ser.is_open:
            if not cmd.startswith(("G0 ", "G1 ")): self.console.append(f"> {cmd}")
            self.ser.write((cmd + "\r\n").encode("utf-8"))
            if cmd.startswith(("G0 ", "G1 ")):
                for pt in cmd.split():
                    if pt.startswith("X"): self.cur_x = float(pt[1:])
                    elif pt.startswith("Y"): self.cur_y = float(pt[1:])
                self.lbl_dro.setText(f"X: {self.cur_x:06.2f} mm | Y: {self.cur_y:06.2f} mm")
        if hasattr(self, "canvas"):
            self.canvas.update_laser_pos(self.cur_x, self.cur_y)
        if hasattr(self, "canvas"):
            self.canvas.update_laser_pos(self.cur_x, self.cur_y)
            self.canvas.update_laser_pos(self.cur_x, self.cur_y)

    def zero_pos(self):
        self.send_cmd("G92 X0 Y0"); self.cur_x, self.cur_y = 0.0, 0.0; self.lbl_dro.setText("X: 000.00 mm | Y: 000.00 mm"); self.canvas.update_laser_pos(0, 0)

    def jog(self, dx, dy):
        rects = [it.sceneBoundingRect() for it in self.canvas.scene.items() if it.data(0) == "user_shape"]
        if not rects:
            self.console.append("(!) Brak obiektów na planie do obrysowania.")
            return
        x0 = round(max(0.0, min(r.left() for r in rects)), 2)
        x1 = round(min(BED_W, max(r.right() for r in rects)), 2)
        y0 = round(max(0.0, BED_H - max(r.bottom() for r in rects)), 2)
        y1 = round(min(BED_H, BED_H - min(r.top() for r in rects)), 2)
        self.console.append(f"--- Frame 1:1 -> X: {x0}..{x1} mm | Y: {y0}..{y1} mm ---")
        for c in ["G21", "G90", f"G0 X{x0} Y{y0}", "M3 S10",
                  f"G1 X{x1} Y{y0} F3000", f"G1 X{x1} Y{y1} F3000",
                  f"G1 X{x0} Y{y1} F3000", f"G1 X{x0} Y{y0} F3000", "M5"]:
            self.send_cmd(c)

    def poll_serial(self):
        if not (self.ser and self.ser.is_open): return
        try:
            while self.ser.in_waiting:
                line = self.ser.readline().decode("utf-8", errors="ignore").strip()
                if not line: continue
                if line == "ok" or line.endswith("ok"):
                    self.waiting_ok = False
                    if self.job_timer.isActive(): self.step_job()
                    continue
                if line.startswith("error:"): self.waiting_ok = False
                if not line.startswith("<"): self.console.append(f"< {line}")
        except Exception: pass

    def run_frame(self):
        items = [it for it in self.canvas.scene.items() if it.data(0) == "user_shape"]
        if not items: return
        rect = items[0].sceneBoundingRect()
        for it in items[1:]: rect = rect.united(it.sceneBoundingRect())
        x0, x1 = round(max(0.0, rect.left()), 2), round(min(BED_W, rect.right()), 2)
        y0, y1 = round(max(0.0, BED_H - rect.bottom()), 2), round(min(BED_H, BED_H - rect.top()), 2)
        self.job_lines = ["G21", "G90", "M3 S10", f"G0 X{x0} Y{y0}", f"G1 X{x1} Y{y0} F3500", f"G1 X{x1} Y{y1} F3500", f"G1 X{x0} Y{y1} F3500", f"G1 X{x0} Y{y0} F3500", "M5", "G0 X0 Y0"]
        if self.ser and self.ser.is_open:
            self.job_idx = 0; self.waiting_ok = False; self.job_timer.start(5); self.step_job()

    def start_burn(self):
        self.job_lines = self.canvas.export_to_gcode(self.spin_pwr.value(), self.spin_spd.value())
        self.console.append(f"--- Start: {len(self.job_lines)} linii G-code ---")
        if self.ser and self.ser.is_open:
            self.job_idx = 0; self.waiting_ok = False; self.job_timer.start(5); self.step_job()

    def step_job(self):
        if self.waiting_ok:
            if (time.time() - getattr(self, "last_cmd_ts", 0.0)) < 1.5: return
            self.waiting_ok = False
        if self.job_idx < len(self.job_lines):
            cmd = self.job_lines[self.job_idx]; self.job_idx += 1; self.waiting_ok = True; self.last_cmd_ts = time.time(); self.send_cmd(cmd)
        else:
            self.job_timer.stop(); self.waiting_ok = False; self.console.append("--- Wypalanie zakończone! ---")

    def pause_job(self):
        self.job_timer.stop(); self.waiting_ok = False
        if self.ser and self.ser.is_open: self.ser.write(b"!")

    def resume_job(self):
        if self.ser and self.ser.is_open: self.ser.write(b"~")
        if self.job_idx < len(self.job_lines): self.job_timer.start(5); self.step_job()

    def stop_job(self):
        self.job_timer.stop(); self.waiting_ok = False; self.job_lines = []
        if self.ser and self.ser.is_open: self.ser.write(b"\x18"); time.sleep(0.4); self.ser.write(b"M5\n$X\n")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = NobaraPaintLaser()
    win.showMaximized()
    sys.exit(app.exec())
