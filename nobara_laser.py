import os
os.environ["QT_QPA_PLATFORM"] = "xcb"
os.environ["QT_QPA_PLATFORMTHEME"] = "fusion"
os.environ["QT_STYLE_OVERRIDE"] = "Fusion"
os.environ["QT_NO_GLIB"] = "1"

import sys, time, re, math, json, getpass, traceback
import serial, serial.tools.list_ports
import numpy as np
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QComboBox, QFontComboBox, QLabel, QLineEdit, QSpinBox, QTextEdit,
    QGroupBox, QFileDialog, QGraphicsView, QGraphicsScene,
    QGraphicsPathItem, QGraphicsRectItem, QGraphicsEllipseItem,
    QGraphicsLineItem, QGraphicsTextItem, QGraphicsPixmapItem, QGraphicsItem,
    QButtonGroup, QInputDialog, QMenu
)
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QPainterPath, QFont, QPixmap, QImage

BED_W, BED_H = 400.0, 415.0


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
        self.scene.selectionChanged.connect(self.on_selection_changed)
        self.draw_grid()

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
        br = sel[0].sceneBoundingRect()
        painter.save()
        painter.setPen(QPen(QColor("#0066ff"), 0.8, Qt.PenStyle.DashLine))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(br)
        painter.restore()

    def draw_grid(self):
        self.scene.clear()
        bed = QGraphicsRectItem(0, 0, BED_W, BED_H)
        bed.setBrush(QBrush(QColor("#ffffff")))
        bed.setPen(QPen(QColor("#222222"), 1.2))
        bed.setZValue(-10)
        bed.setData(0, "grid")
        self.scene.addItem(bed)

        p_min, p_maj = QPen(QColor("#e0e0e0"), 0.4), QPen(QColor("#bdbdbd"), 0.8)
        for x in range(0, int(BED_W) + 1, 10):
            l = QGraphicsLineItem(x, 0, x, BED_H)
            l.setPen(p_maj if x % 50 == 0 else p_min)
            l.setZValue(-9)
            l.setData(0, "grid")
            self.scene.addItem(l)
        for y in range(0, int(BED_H) + 1, 10):
            l = QGraphicsLineItem(0, y, BED_W, y)
            l.setPen(p_maj if y % 50 == 0 else p_min)
            l.setZValue(-9)
            l.setData(0, "grid")
            self.scene.addItem(l)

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
        self.laser_marker.setBrush(QBrush(QColor("#00c853")))
        self.laser_marker.setPen(QPen(QColor("#1b5e20"), 1.0))
        self.laser_marker.setZValue(50)
        self.laser_marker.setData(0, "grid")
        self.scene.addItem(self.laser_marker)

    def update_laser_pos(self, lx, ly):
        if self.laser_marker:
            self.laser_marker.setRect(lx - 4, (BED_H - ly) - 4, 8, 8)

    def contextMenuEvent(self, event):
        for it in self.items(event.pos()):
            if it.data(0) == "user_shape":
                self.scene.clearSelection()
                it.setSelected(True)
                break
        menu = QMenu()
        act_ctr = menu.addAction("⌖ Center All")
        act_big = menu.addAction("＋ Scale +10%")
        act_sml = menu.addAction("－ Scale -10%")
        act_del = menu.addAction("🗑 Delete Selected")
        action = menu.exec(event.globalPos())
        win = self.window()
        if action == act_ctr and hasattr(win, "center_all"):
            win.center_all()
        elif action == act_big and hasattr(win, "scale_img_by"):
            win.scale_img_by(1.1)
        elif action == act_sml and hasattr(win, "scale_img_by"):
            win.scale_img_by(0.9)
        elif action == act_del and hasattr(win, "delete_selected"):
            win.delete_selected()

    def wheelEvent(self, event):
        f = 1.15 if event.angleDelta().y() > 0 else 0.87
        self.scale(f, f)

    def make_selectable(self, item):
        item.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable | QGraphicsItem.GraphicsItemFlag.ItemIsMovable)
        item.setData(0, "user_shape")

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self.tool == "select":
            super().mousePressEvent(event)
            return
        pt = self.mapToScene(event.pos())
        x, y = max(0.0, min(BED_W, round(pt.x(), 1))), max(0.0, min(BED_H, round(pt.y(), 1)))
        if self.tool == "eraser":
            for it in self.items(event.pos()):
                if it.data(0) == "user_shape":
                    self.scene.removeItem(it)
            self.drawing = True
            return
        self.drawing = True
        self.start_pt = QPointF(x, y)
        pen = QPen(QColor("#d32f2f"), 1.5)
        if self.tool == "pencil":
            self.cur_path = QPainterPath(self.start_pt)
            self.cur_item = QGraphicsPathItem(self.cur_path)
        elif self.tool == "line":
            self.cur_item = QGraphicsLineItem(x, y, x, y)
        elif self.tool == "rect":
            self.cur_item = QGraphicsRectItem(x, y, 1, 1)
        elif self.tool == "circle":
            self.cur_item = QGraphicsEllipseItem(x, y, 1, 1)
        elif self.tool == "star":
            self.cur_item = QGraphicsPathItem()
        if self.cur_item:
            self.cur_item.setPen(pen)
            self.make_selectable(self.cur_item)
            self.scene.addItem(self.cur_item)

    def mouseMoveEvent(self, event):
        if self.tool == "select" or not self.drawing:
            super().mouseMoveEvent(event)
            return
        pt = self.mapToScene(event.pos())
        x, y = max(0.0, min(BED_W, round(pt.x(), 1))), max(0.0, min(BED_H, round(pt.y(), 1)))
        if self.tool == "eraser":
            for it in self.items(event.pos()):
                if it.data(0) == "user_shape":
                    self.scene.removeItem(it)
            return
        x0, y0 = self.start_pt.x(), self.start_pt.y()
        if self.tool == "pencil" and self.cur_path:
            self.cur_path.lineTo(x, y)
            self.cur_item.setPath(self.cur_path)
        elif self.tool == "line" and self.cur_item:
            self.cur_item.setLine(x0, y0, x, y)
        elif self.tool in ("rect", "circle") and self.cur_item:
            self.cur_item.setRect(min(x0, x), min(y0, y), abs(x - x0), abs(y - y0))
        elif self.tool == "star" and self.cur_item:
            ro = math.hypot(x - x0, y - y0)
            ri = ro * 0.4
            path = QPainterPath()
            for i in range(11):
                r = ro if i % 2 == 0 else ri
                a = -math.pi / 2 + i * math.pi / 5
                px, py = x0 + r * math.cos(a), y0 + r * math.sin(a)
                if i == 0:
                    path.moveTo(px, py)
                else:
                    path.lineTo(px, py)
            self.cur_item.setPath(path)

    def mouseReleaseEvent(self, event):
        if self.tool == "select":
            super().mouseReleaseEvent(event)
            return
        self.drawing = False
        self.cur_item = None
        self.cur_path = None

    def export_to_gcode(self, power, speed):
        gcode = ["G21", "G90", "M4 S0"]

        # 1. Raster 1:1 dla tekstu oraz wczytanych obrazów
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

            arr = np.array([
                np.frombuffer(qimg.constBits() + i * qimg.bytesPerLine(), dtype=np.uint8, count=w_px)
                for i in range(h_px)
            ])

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

        # 2. Wczytane pliki G-code (data(1)) oraz kształty wektorowe
        for it in reversed(self.scene.items()):
            if it.data(0) != "user_shape" or isinstance(it, (QGraphicsTextItem, QGraphicsPixmapItem)):
                continue

            saved_gcode = it.data(1)
            if isinstance(saved_gcode, list) and len(saved_gcode) > 0:
                p_off = it.scenePos()
                dx, dy = p_off.x(), -p_off.y()
                for gl in saved_gcode:
                    u = gl.strip().upper()
                    if u.startswith(("G0 ", "G1 ")):
                        parts = u.split()
                        out_p = [parts[0]]
                        for pt in parts[1:]:
                            if pt.startswith("X"):
                                nx = round(max(0.0, min(BED_W, float(pt[1:]) + dx)), 2)
                                out_p.append(f"X{nx}")
                            elif pt.startswith("Y"):
                                ny = round(max(0.0, min(BED_H, float(pt[1:]) + dy)), 2)
                                out_p.append(f"Y{ny}")
                            else:
                                out_p.append(pt)
                        gcode.append(" ".join(out_p))
                    elif not u.startswith(("M5", "G0 X0")):
                        gcode.append(gl.strip())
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
        self.setWindowTitle("NobaraLaser Paint & CAD v3.0 (400x415 mm) — Alfatechnika")
        self.ser = None
        self.job_lines = []
        self.job_idx = 0
        self.waiting_ok = False
        self.last_cmd_ts = 0.0
        self.cur_x, self.cur_y = 0.0, 0.0
        self.init_ui()
        self.refresh_ports()
        self.rx_timer = QTimer(self)
        self.rx_timer.timeout.connect(self.poll_serial)
        self.rx_timer.start(25)
        self.job_timer = QTimer(self)
        self.job_timer.timeout.connect(self.step_job)

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_lay = QHBoxLayout(central)

        # Lewy panel sterowania
        left = QVBoxLayout()
        conn_box = QGroupBox("1. GRBL Connection (400x415 mm)")
        c_lay = QHBoxLayout(conn_box)
        self.cmb_ports = QComboBox()
        self.btn_ref = QPushButton("Refresh")
        self.btn_ref.clicked.connect(self.refresh_ports)
        self.btn_conn = QPushButton("Connect")
        self.btn_conn.clicked.connect(self.toggle_conn)
        c_lay.addWidget(self.cmb_ports)
        c_lay.addWidget(self.btn_ref)
        c_lay.addWidget(self.btn_conn)
        left.addWidget(conn_box)

        jog_box = QGroupBox("2. Manual Control (JOG)")
        j_lay = QVBoxLayout(jog_box)
        self.lbl_dro = QLabel("X: 000.00 mm | Y: 000.00 mm")
        self.lbl_dro.setStyleSheet("background:#111; color:#00e676; font-size:16px; font-weight:bold; font-family:monospace; padding:6px;")
        j_lay.addWidget(self.lbl_dro)

        s_row = QHBoxLayout()
        s_row.addWidget(QLabel("Step [mm]:"))
        self.spin_step = QSpinBox()
        self.spin_step.setRange(1, 100)
        self.spin_step.setValue(10)
        s_row.addWidget(self.spin_step)
        j_lay.addLayout(s_row)

        b_up = QPushButton("▲ Y+")
        b_up.clicked.connect(lambda: self.jog(0, self.spin_step.value()))
        j_lay.addWidget(b_up)

        m_row = QHBoxLayout()
        b_home = QPushButton("Home ($H)")
        b_home.clicked.connect(self.home_machine)
        b_left = QPushButton("◄ X-")
        b_left.clicked.connect(lambda: self.jog(-self.spin_step.value(), 0))
        b_zero = QPushButton("ZERO (0,0)")
        b_zero.setStyleSheet("background:#2e7d32; color:white; font-weight:bold;")
        b_zero.clicked.connect(self.zero_pos)
        b_right = QPushButton("X+ ►")
        b_right.clicked.connect(lambda: self.jog(self.spin_step.value(), 0))
        m_row.addWidget(b_home)
        m_row.addWidget(b_left)
        m_row.addWidget(b_zero)
        m_row.addWidget(b_right)
        j_lay.addLayout(m_row)

        b_dn = QPushButton("▼ Y-")
        b_dn.clicked.connect(lambda: self.jog(0, -self.spin_step.value()))
        j_lay.addWidget(b_dn)

        a_row = QHBoxLayout()
        b_unl = QPushButton("Unlock ($X)")
        b_unl.setStyleSheet("background:#ef6c00; color:white;")
        b_unl.clicked.connect(lambda: self.send_cmd("$X"))
        b_foc = QPushButton("Focus (1%)")
        b_foc.clicked.connect(lambda: self.send_cmd("M3 S10"))
        b_off = QPushButton("Laser Off (M5)")
        b_off.clicked.connect(lambda: self.send_cmd("M5"))
        a_row.addWidget(b_unl)
        a_row.addWidget(b_foc)
        a_row.addWidget(b_off)
        j_lay.addLayout(a_row)
        left.addWidget(jog_box)

        job_box = QGroupBox("3. Laser Parameters & Start")
        jb_lay = QVBoxLayout(job_box)
        p_row = QHBoxLayout()
        p_row.addWidget(QLabel("Power (0-1000):"))
        self.spin_pwr = QSpinBox()
        self.spin_pwr.setRange(1, 1000)
        self.spin_pwr.setValue(400)
        p_row.addWidget(self.spin_pwr)

        p_row.addWidget(QLabel("Speed:"))
        self.spin_spd = QSpinBox()
        self.spin_spd.setRange(100, 10000)
        self.spin_spd.setValue(2800)
        p_row.addWidget(self.spin_spd)

        p_row.addWidget(QLabel("Passes:"))
        self.spin_passes = QSpinBox()
        self.spin_passes.setRange(1, 10)
        self.spin_passes.setValue(1)
        p_row.addWidget(self.spin_passes)
        jb_lay.addLayout(p_row)

        act_row = QHBoxLayout()
        b_frm = QPushButton("Frame")
        b_frm.clicked.connect(self.run_frame)
        b_burn = QPushButton("▶ ENGRAVE DRAWING")
        b_burn.setStyleSheet("background:#c62828; color:white; font-weight:bold; padding:8px;")
        b_burn.clicked.connect(self.start_burn)
        b_pause = QPushButton("❚❚ Pause")
        b_pause.clicked.connect(self.pause_job)
        b_res = QPushButton("▶ Resume")
        b_res.clicked.connect(self.resume_job)
        b_stop = QPushButton("■ STOP")
        b_stop.clicked.connect(self.stop_job)
        act_row.addWidget(b_frm)
        act_row.addWidget(b_burn)
        act_row.addWidget(b_pause)
        act_row.addWidget(b_res)
        act_row.addWidget(b_stop)
        jb_lay.addLayout(act_row)
        left.addWidget(job_box)

        cmd_row = QHBoxLayout()
        self.txt_cmd = QLineEdit()
        self.txt_cmd.setPlaceholderText("GRBL command (e.g. $$, $X, $H)...")
        self.txt_cmd.returnPressed.connect(lambda: (self.send_cmd(self.txt_cmd.text().strip()), self.txt_cmd.clear()))
        btn_send = QPushButton("Send")
        btn_send.clicked.connect(lambda: (self.send_cmd(self.txt_cmd.text().strip()), self.txt_cmd.clear()))
        cmd_row.addWidget(self.txt_cmd)
        cmd_row.addWidget(btn_send)
        left.addLayout(cmd_row)

        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setStyleSheet("background:#111; color:#00e676; font-family:monospace;")
        left.addWidget(self.console)
        main_lay.addLayout(left, 1)

        # Prawy panel rysowania
        right = QVBoxLayout()
        toolbar = QHBoxLayout()
        toolbar2 = QHBoxLayout()
        self.grp_tools = QButtonGroup(self)

        tools = [
            ("select", "↖ Select / Move"),
            ("pencil", "✎ Pencil"),
            ("line", "╱ Line"),
            ("rect", "▭ Rectangle"),
            ("circle", "◯ Circle"),
            ("star", "☆ Star"),
            ("eraser", "⌫ Eraser"),
        ]
        for tid, label in tools:
            btn = QPushButton(label)
            btn.setCheckable(True)
            if tid == "pencil":
                btn.setChecked(True)
            btn.clicked.connect(lambda checked, m=tid: self.set_tool(m))
            self.grp_tools.addButton(btn)
            toolbar.addWidget(btn)

        b_big = QPushButton("+10%")
        b_big.clicked.connect(lambda: self.scale_img_by(1.1))
        toolbar.addWidget(b_big)

        b_sml = QPushButton("-10%")
        b_sml.clicked.connect(lambda: self.scale_img_by(0.9))
        toolbar.addWidget(b_sml)

        b_load = QPushButton("📂 Load")
        b_load.clicked.connect(self.load_file_item)
        toolbar2.addWidget(b_load)

        b_save = QPushButton("💾 Save")
        b_save.clicked.connect(self.save_gcode_file)
        toolbar2.addWidget(b_save)

        b_txt = QPushButton("T Add Text")
        b_txt.clicked.connect(self.add_text_item)
        toolbar2.addWidget(b_txt)

        self.cmb_font = QFontComboBox()
        self.cmb_font.setMaximumWidth(150)
        self.cmb_font.currentFontChanged.connect(self.update_selected_font)
        toolbar2.addWidget(self.cmb_font)

        self.spin_fsize = QSpinBox()
        self.spin_fsize.setRange(8, 120)
        self.spin_fsize.setValue(24)
        self.spin_fsize.valueChanged.connect(self.update_selected_font)
        toolbar2.addWidget(self.spin_fsize)

        b_ctr = QPushButton("⌖ Center")
        b_ctr.clicked.connect(self.center_all)
        toolbar2.addWidget(b_ctr)

        b_undo = QPushButton("↶ Undo")
        b_undo.clicked.connect(self.undo_last_item)
        toolbar2.addWidget(b_undo)

        b_del = QPushButton("Delete Sel.")
        b_del.clicked.connect(self.delete_selected)
        toolbar2.addWidget(b_del)

        b_clr = QPushButton("Clear Canvas")
        b_clr.clicked.connect(lambda: self.canvas.draw_grid())
        toolbar2.addWidget(b_clr)

        right.addLayout(toolbar)
        right.addLayout(toolbar2)
        self.canvas = PaintCanvasView()
        right.addWidget(self.canvas)
        main_lay.addLayout(right, 3)

    def set_tool(self, mode):
        self.canvas.tool = mode
        self.canvas.setDragMode(QGraphicsView.DragMode.RubberBandDrag if mode == "select" else QGraphicsView.DragMode.NoDrag)

    def scale_img_by(self, factor):
        items = self.canvas.scene.selectedItems() or [i for i in self.canvas.scene.items() if i.data(0) == "user_shape"]
        for it in items:
            if it.data(0) == "user_shape":
                it.setScale(it.scale() * factor)

    def add_text_item(self):
        txt, ok = QInputDialog.getMultiLineText(self, "Add Text", "Enter text to engrave:", "Foundry Street\nRollers Arms")
        if not ok or not txt.strip():
            return
        ti = QGraphicsTextItem(txt)
        f = QFont(self.cmb_font.currentFont().family(), self.spin_fsize.value(), QFont.Weight.Bold)
        ti.setFont(f)
        ti.setDefaultTextColor(QColor("#000000"))
        self.canvas.make_selectable(ti)
        self.canvas.scene.addItem(ti)
        self.center_all()

    def update_selected_font(self):
        f = QFont(self.cmb_font.currentFont().family(), self.spin_fsize.value(), QFont.Weight.Bold)
        for it in self.canvas.scene.selectedItems():
            if isinstance(it, QGraphicsTextItem):
                it.setFont(f)

    def center_all(self):
        items = [it for it in self.canvas.scene.items() if it.data(0) == "user_shape"]
        if not items:
            return
        rect = items[0].sceneBoundingRect()
        for it in items[1:]:
            rect = rect.united(it.sceneBoundingRect())
        dx = (BED_W / 2.0) - rect.center().x()
        dy = (BED_H / 2.0) - rect.center().y()
        for it in items:
            it.moveBy(dx, dy)

    def undo_last_item(self):
        for it in self.canvas.scene.items():
            if it.data(0) == "user_shape":
                self.canvas.scene.removeItem(it)
                break

    def delete_selected(self):
        for it in self.canvas.scene.selectedItems():
            if it.data(0) == "user_shape":
                self.canvas.scene.removeItem(it)

    def save_gcode_file(self):
        lines = self.canvas.export_to_gcode(self.spin_pwr.value(), self.spin_spd.value())
        if len(lines) <= 5:
            self.console.append("(!) Nothing on canvas to save.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Project & G-code", os.path.expanduser("~/projekt_laser.gcode"),
            "G-code / JSON (*.gcode *.json)", options=QFileDialog.Option.DontUseNativeDialog
        )
        if not path:
            return
        base = os.path.splitext(path)[0]
        with open(base + ".gcode", "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        self.console.append(f"--- Saved {os.path.basename(base)}.gcode ({len(lines)} lines) ---")

    def load_file_item(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load Image or G-code", os.path.expanduser("~"),
            "Supported (*.gcode *.nc *.png *.jpg *.jpeg *.bmp);;All (*)",
            options=QFileDialog.Option.DontUseNativeDialog
        )
        if not path:
            return
        ext = os.path.splitext(path)[1].lower()
        if ext in (".gcode", ".nc"):
            glines = [ln.strip() for ln in open(path, encoding="utf-8", errors="ignore") if ln.strip() and not ln.strip().startswith((";", "("))]
            pp = QPainterPath()
            cx, cy = 0.0, 0.0
            for gl in glines:
                u = gl.upper()
                if u.startswith(("G0 ", "G1 ")):
                    nx, ny = cx, cy
                    for pt in u.split()[1:]:
                        if pt.startswith("X"):
                            nx = float(pt[1:])
                        elif pt.startswith("Y"):
                            ny = float(pt[1:])
                    if u.startswith("G1 "):
                        pp.moveTo(cx, BED_H - cy)
                        pp.lineTo(nx, BED_H - ny)
                    cx, cy = nx, ny
            pi = QGraphicsPathItem(pp)
            pi.setPen(QPen(QColor("#d32f2f"), 1.0))
            pi.setData(1, glines)
            self.canvas.make_selectable(pi)
            self.canvas.scene.addItem(pi)
            self.console.append(f"--- Loaded G-code: {os.path.basename(path)} ({len(glines)} lines) ---")
        else:
            pm = QPixmap(path)
            if pm.isNull():
                self.console.append("(!) Failed to load image.")
                return
            it = QGraphicsPixmapItem(pm)
            if pm.width() > 0:
                it.setScale(min(320.0, float(pm.width())) / pm.width())
            it.setTransformationMode(Qt.TransformationMode.FastTransformation)
            self.canvas.make_selectable(it)
            self.canvas.scene.addItem(it)
            self.center_all()
            self.console.append(f"--- Loaded image: {os.path.basename(path)} ({pm.width()}x{pm.height()} px) ---")

    def refresh_ports(self):
        self.cmb_ports.clear()
        for p in serial.tools.list_ports.comports():
            self.cmb_ports.addItem(p.device)

    def toggle_conn(self):
        if self.ser and self.ser.is_open:
            self.ser.close()
            self.btn_conn.setText("Connect")
            self.console.append("--- Disconnected ---")
            return
        port = self.cmb_ports.currentText()
        if not port:
            return
        try:
            self.ser = serial.Serial()
            self.ser.port = port
            self.ser.baudrate = 115200
            self.ser.timeout = 0.05
            self.ser.dtr = True
            self.ser.rts = False
            self.ser.open()
            time.sleep(0.2)
            self.ser.write(b"\r\n\r\n")
            self.btn_conn.setText("Disconnect")
            self.console.append(f"Connected to {port}")
        except Exception as e:
            self.console.append(f"(!) Port error: {e}")

    def send_cmd(self, cmd):
        cmd = cmd.split(";")[0].strip()
        if not cmd or cmd.startswith("("):
            return
        self.console.append(f"> {cmd}")
        if self.ser and self.ser.is_open:
            self.ser.write((cmd + "\r\n").encode("utf-8"))

    def poll_serial(self):
        if not (self.ser and self.ser.is_open):
            return
        try:
            while self.ser.in_waiting:
                line = self.ser.readline().decode("utf-8", errors="ignore").strip()
                if not line:
                    continue
                if line == "ok" or line.endswith("ok") or line.startswith("error:"):
                    self.waiting_ok = False
                if line != "ok":
                    self.console.append(f"< {line}")
        except Exception:
            pass

    def home_machine(self):
        self.cur_x, self.cur_y = 0.0, 0.0
        self.lbl_dro.setText("X: 000.00 mm | Y: 000.00 mm")
        self.canvas.update_laser_pos(0.0, 0.0)
        self.send_cmd("$H")

    def zero_pos(self):
        self.cur_x, self.cur_y = 0.0, 0.0
        self.lbl_dro.setText("X: 000.00 mm | Y: 000.00 mm")
        self.canvas.update_laser_pos(0.0, 0.0)
        self.send_cmd("G92 X0 Y0")

    def jog(self, dx, dy):
        self.cur_x = round(max(0.0, min(BED_W, self.cur_x + dx)), 2)
        self.cur_y = round(max(0.0, min(BED_H, self.cur_y + dy)), 2)
        self.lbl_dro.setText(f"X: {self.cur_x:06.2f} mm | Y: {self.cur_y:06.2f} mm")
        self.canvas.update_laser_pos(self.cur_x, self.cur_y)
        self.send_cmd("G90")
        self.send_cmd(f"G0 X{self.cur_x:.2f} Y{self.cur_y:.2f}")

    def run_frame(self):
        items = [it for it in self.canvas.scene.items() if it.data(0) == "user_shape"]
        if not items:
            self.console.append("(!) Nothing on canvas to frame.")
            return
        rect = items[0].sceneBoundingRect()
        for it in items[1:]:
            rect = rect.united(it.sceneBoundingRect())
        x0, x1 = round(max(0.0, rect.left()), 2), round(min(BED_W, rect.right()), 2)
        y0, y1 = round(max(0.0, BED_H - rect.bottom()), 2), round(min(BED_H, BED_H - rect.top()), 2)
        self.job_lines = [
            "G21", "G90", "M3 S10",
            f"G0 X{x0} Y{y0}",
            f"G1 X{x1} Y{y0} F3500",
            f"G1 X{x1} Y{y1} F3500",
            f"G1 X{x0} Y{y1} F3500",
            f"G1 X{x0} Y{y0} F3500",
            "M5", "G0 X0 Y0"
        ]
        if self.ser and self.ser.is_open:
            self.job_idx = 0
            self.waiting_ok = False
            self.job_timer.start(5)
            self.step_job()

    def start_burn(self):
        base_lines = self.canvas.export_to_gcode(self.spin_pwr.value(), self.spin_spd.value())
        if len(base_lines) <= 5:
            self.console.append("(!) Nothing on canvas to engrave — add text, shape, or load a file!")
            return
        passes = self.spin_passes.value()
        if passes > 1:
            body = base_lines[3:-2]
            self.job_lines = base_lines[:3] + (body * passes) + base_lines[-2:]
        else:
            self.job_lines = base_lines
        self.console.append(f"--- Start: {len(self.job_lines)} G-code lines (Passes: {passes}) ---")
        if self.ser and self.ser.is_open:
            self.job_idx = 0
            self.waiting_ok = False
            self.job_timer.start(5)
            self.step_job()

    def step_job(self):
        if self.waiting_ok:
            if (time.time() - self.last_cmd_ts) < 1.5:
                return
            self.waiting_ok = False
        if self.job_idx < len(self.job_lines):
            cmd = self.job_lines[self.job_idx]
            self.job_idx += 1
            self.waiting_ok = True
            self.last_cmd_ts = time.time()
            self.send_cmd(cmd)
        else:
            self.job_timer.stop()
            self.waiting_ok = False
            self.console.append("--- Engraving finished! ---")

    def pause_job(self):
        if self.ser and self.ser.is_open:
            self.ser.write(b"!")
            self.console.append("❚❚ PAUSE (!)")

    def resume_job(self):
        if self.ser and self.ser.is_open:
            self.ser.write(b"~")
            self.console.append("▶ RESUME (~)")

    def stop_job(self):
        self.job_timer.stop()
        self.waiting_ok = False
        if self.ser and self.ser.is_open:
            self.ser.write(b"\x18")
            time.sleep(0.1)
            self.send_cmd("M5")
        self.console.append("■ EMERGENCY STOP")


if __name__ == "__main__":
    def _safe_excepthook(exc_type, exc_val, exc_tb):
        traceback.print_exception(exc_type, exc_val, exc_tb)
    sys.excepthook = _safe_excepthook

    app = QApplication(sys.argv)
    win = NobaraPaintLaser()
    win.resize(1380, 820)
    win.show()
    sys.exit(app.exec())
