import utils.session
import sys
from mpcalc import MathEngine
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, 
                               QGridLayout, QPushButton, QLineEdit, QScrollArea, QLabel, QComboBox, QSizePolicy, QStackedWidget, QTabWidget,QDialog)
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QLinearGradient, QShortcut, QKeySequence
from PySide6.QtCore import Qt, QRectF
from PySide6.QtWidgets import QPushButton, QSizePolicy
from PySide6.QtCore import Qt, QRectF, QSettings, QTimer
import sqlite3
from converter_engine import ConverterEngine
from converter_ui import ConverterUI

class HistoryDB:
    def __init__(self, db_name="calculator_history.db"):
        self.conn = sqlite3.connect(db_name)
        self.create_tables()

    def create_tables(self):
        cursor = self.conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                expression TEXT,
                result TEXT,
                is_starred INTEGER DEFAULT 0,
                starred_at DATETIME,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        self.conn.commit()

    def add_item(self, expr, res, starred=False):
        cursor = self.conn.cursor()
        if starred:
            cursor.execute("INSERT INTO history (expression, result, is_starred, starred_at) VALUES (?, ?, 1, CURRENT_TIMESTAMP)", (expr, res))
        else:
            cursor.execute("INSERT INTO history (expression, result, is_starred) VALUES (?, ?, 0)", (expr, res))
        self.conn.commit()
        return cursor.lastrowid

    def toggle_star(self, item_id, force_star=False):
        cursor = self.conn.cursor()
        if force_star:
            cursor.execute("UPDATE history SET is_starred = 1, starred_at = CURRENT_TIMESTAMP WHERE id = ?", (item_id,))
        else:
            # Flips the star status and updates the interaction timestamp
            cursor.execute("UPDATE history SET is_starred = CASE WHEN is_starred = 1 THEN 0 ELSE 1 END, starred_at = CURRENT_TIMESTAMP WHERE id = ?", (item_id,))
        self.conn.commit()

    def update_result(self, item_id, new_res):
        cursor = self.conn.cursor()
        cursor.execute("UPDATE history SET result = ? WHERE id = ?", (new_res, item_id))
        self.conn.commit()

    def update_item(self, item_id, new_expr, new_res):
        cursor = self.conn.cursor()
        cursor.execute("UPDATE history SET expression = ?, result = ? WHERE id = ?", (new_expr, new_res, item_id))
        self.conn.commit()

    def get_history(self, only_starred=False):
        cursor = self.conn.cursor()
        query = "SELECT id, expression, result, is_starred FROM history"
        if only_starred:
            query += " WHERE is_starred = 1"
        query += " ORDER BY id DESC"
        cursor.execute(query)
        return [{"id": r[0], "expr": r[1], "res": r[2], "starred": bool(r[3])} for r in cursor.fetchall()]

    def get_last_starred(self):
        cursor = self.conn.cursor()
        # --- FIXED: Now targets the item that was most recently interacted with! ---
        cursor.execute("SELECT id, expression, result, is_starred FROM history WHERE is_starred = 1 ORDER BY starred_at DESC LIMIT 1")
        row = cursor.fetchone()
        if row: return {"id": row[0], "expr": row[1], "res": row[2], "starred": bool(row[3])}
        return None

    def delete_item(self, item_id):
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM history WHERE id = ?", (item_id,))
        self.conn.commit()

    def clear_all(self):
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM history")
        self.conn.commit()

    def unstar_all(self):
        cursor = self.conn.cursor()
        cursor.execute("UPDATE history SET is_starred = 0")
        self.conn.commit()

# --- NEW: Popup Window for Hover & Long-Press Menus ---
class ButtonPopupWindow(QWidget):
    def __init__(self, parent_btn, options, callback):
        # --- FIXED: Use Qt.Tool so it doesn't steal focus and cause blinking! ---
        super().__init__(parent_btn.window(), Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint | Qt.WindowStaysOnTopHint)
        self.parent_btn = parent_btn 
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating) # <--- CRITICAL FIX
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.bg_widget = QWidget()
        self.bg_widget.setStyleSheet("""
            QWidget {
                background-color: rgba(26, 31, 43, 230); 
                border-radius: 12px; 
                border: 1px solid rgba(0, 238, 255, 80);
            }
        """)
        bg_layout = QGridLayout(self.bg_widget)
        bg_layout.setSpacing(5)
        bg_layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(self.bg_widget)

        # Auto-format into 2 columns if there are more than 2 items
        cols = 2 if len(options) > 2 else len(options)
        
        for idx, opt_text in enumerate(options):
            btn = AsymmetricalButton(
                opt_text, 
                color_start=parent_btn.color_start.name(), 
                color_end=parent_btn.color_end.name(), 
                text_color=parent_btn.text_color.name()
            )
            btn.popup_options = None 
            btn.setFixedSize(55, 45) 
            
            btn.clicked.connect(self.hide)
            btn.clicked.connect(lambda checked=False, t=opt_text: callback(custom_text=t))
            
            row, col = divmod(idx, cols)
            bg_layout.addWidget(btn, row, col)
                # --- NEW: Popup Mouse Tracking ---
    def enterEvent(self, event):
        super().enterEvent(event)
        self.parent_btn.hide_timer.stop() # Cancel the hide timer because we successfully entered the menu!

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.hide() # Instantly hide when moving mouse away from the popup


class AsymmetricalButton(QPushButton):
    def __init__(self, text, color_start="#ffe53b", color_end="#ff2525", text_color="black"):
        super().__init__(text)
        
        self.color_start = QColor(color_start)
        self.color_end = QColor(color_end)
        self.text_color = QColor(text_color)
        
        self.hover_start = self.color_start.lighter(115) 
        self.hover_end = self.color_end.lighter(115)
        
        self.setStyleSheet("background: transparent; border: none;")
        # --- NEW: Hover & Long-Press Timer Logic ---
        self.popup_options = None
        self.popup_callback = None
        self.popup_window = None
        
        self.hover_timer = QTimer(self)
        self.hover_timer.setSingleShot(True)
        self.hover_timer.timeout.connect(self.show_popup)
        
        self.hide_timer = QTimer(self) # <--- NEW
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self.hide_popup)
        
        self.press_timer = QTimer(self)
        self.press_timer.setSingleShot(True)
        self.press_timer.timeout.connect(self.show_popup)

    def set_popup_options(self, options, callback, direction="up"):
        self.popup_options = options
        self.popup_callback = callback
        self.popup_direction = direction

    def enterEvent(self, event):
        super().enterEvent(event)
        if self.popup_options:
            self.hide_timer.stop() # <--- NEW: Prevent closing if we move back to the button
            self.hover_timer.start(400) 

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.hover_timer.stop()
        # --- NEW: Give user 300ms to cross the gap to the popup ---
        if self.popup_window and self.popup_window.isVisible():
            self.hide_timer.start(300) 

    def hide_popup(self):
        # --- FIXED: Double check the mouse position to ensure it actually left ---
        if self.underMouse():
            return
        if self.popup_window and self.popup_window.underMouse():
            return
            
        if self.popup_window and self.popup_window.isVisible():
            self.popup_window.hide()

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if self.popup_options:
            self.press_timer.start(500) # 500ms delay for long-press on touchscreens

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.press_timer.stop()

    def show_popup(self):
        if not self.popup_options: return
        if self.popup_window and self.popup_window.isVisible(): return
            
        self.popup_window = ButtonPopupWindow(self, self.popup_options, self.popup_callback)
        self.popup_window.adjustSize()
        
        # Position it perfectly centered above the button
        pos = self.mapToGlobal(self.rect().topLeft())
        x_offset = (self.width() - self.popup_window.width()) // 2
        if getattr(self, 'popup_direction', 'up') == "down":
            y_offset = self.height() + 5
        else:
            y_offset = -self.popup_window.height() - 5
            # Still flip below if it hits the physical top of the screen
            if pos.y() + y_offset < 0:
                y_offset = self.height() + 5

        self.popup_window.move(pos.x() + x_offset, pos.y() + y_offset)
        self.popup_window.show()
        
    def set_colors(self, color_start, color_end, text_color):
        """Allows the theme engine to instantly change the button's gradient and trigger a repaint."""
        self.color_start = QColor(color_start)
        self.color_end = QColor(color_end)
        self.text_color = QColor(text_color)
        
        self.hover_start = self.color_start.lighter(115) 
        self.hover_end = self.color_end.lighter(115)
        
        self.update()  # Force PySide6 to instantly redraw the button

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = QRectF(self.rect()).adjusted(1, 1, -2, -2)
        w, h = rect.width(), rect.height()

        base_hr = 80.0
        base_vr1 = 40.0  
        base_vr2 = 100.0 

        scale_x = w / (base_hr * 2)
        scale_y_left = h / (base_vr1 + base_vr2)
        scale_y_right = h / (base_vr2 + base_vr1)
        f = min(1.0, scale_x, scale_y_left, scale_y_right)

        hr = base_hr * f
        vr1 = base_vr1 * f
        vr2 = base_vr2 * f

        path = QPainterPath()
        path.moveTo(hr, 0)
        path.lineTo(w - hr, 0)
        path.arcTo(w - 2 * hr, 0, 2 * hr, 2 * vr2, 90, -90)
        path.lineTo(w, h - vr1)
        path.arcTo(w - 2 * hr, h - 2 * vr1, 2 * hr, 2 * vr1, 0, -90)
        path.lineTo(hr, h)
        path.arcTo(0, h - 2 * vr2, 2 * hr, 2 * vr2, 270, -90)
        path.lineTo(0, vr1)
        path.arcTo(0, 0, 2 * hr, 2 * vr1, 180, -90)
        path.closeSubpath()

        gradient = QLinearGradient(0, 0, w, h)
        if self.underMouse():
            gradient.setColorAt(0.0, self.hover_start)
            gradient.setColorAt(1.0, self.hover_end)
        else:
            gradient.setColorAt(0.0, self.color_start)
            gradient.setColorAt(1.0, self.color_end)

        painter.fillPath(path, gradient)

        pen = QPen(QColor("#1a1f2b")) 
        pen.setWidth(2)               
        painter.setPen(pen)
        painter.drawPath(path)

        painter.setPen(self.text_color)
        font = self.font()
        text_str = self.text()
        if "\n" in text_str:
            # 1. Targets ONLY the Converter Home Cards
            dynamic_font_size = max(12, int(h * 0.25))

        elif len(self.text()) > 3:
            dynamic_font_size = max(9, int(h * 0.45)) 
        else:
            dynamic_font_size = max(10, int(h * 0.55))
        font.setPixelSize(dynamic_font_size)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(rect, Qt.AlignCenter, self.text())

class ResponsiveDisplay(QLineEdit):
    def __init__(self, text, size_ratio=0.5):
        super().__init__(text)
        self.size_ratio = size_ratio

    def update_font_size(self):
        """Forces the font to recalculate instantly when ratios swap."""
        h = self.height()
        if h > 0:
            font = self.font()
            dynamic_font_size = max(12, int(h * self.size_ratio))
            font.setPixelSize(dynamic_font_size)
            self.setFont(font)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_font_size()

    def wheelEvent(self, event):
        delta_y = event.angleDelta().y()
        delta_x = event.angleDelta().x()
        delta = delta_y if abs(delta_y) > abs(delta_x) else delta_x
        step = 2
        current_pos = self.cursorPosition()
        
        if delta > 0:
            self.setCursorPosition(max(0, current_pos - step))
        else:
            self.setCursorPosition(min(len(self.text()), current_pos + step))

class CollapsibleSection(QWidget):
    def __init__(self, title):
        super().__init__()
        self.title_text = title
        self.toggle_btn = QPushButton(f"{self.title_text}  ▼")
        self.toggle_btn.setObjectName("settingsSection") 
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.setChecked(False) 
        self.toggle_btn.toggled.connect(self.on_toggle)
        self.content_area = QWidget()
        self.content_area.hide()
        self.content_layout = QVBoxLayout(self.content_area)
        self.content_layout.setContentsMargins(10, 10, 10, 10)
        self.content_layout.setSpacing(10)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(2)
        main_layout.addWidget(self.toggle_btn)
        main_layout.addWidget(self.content_area)

    def on_toggle(self, checked):
        self.toggle_btn.setText(f"{self.title_text}  {'▲' if checked else '▼'}")
        self.content_area.setVisible(checked)

class ThemeCard(QWidget):
    def __init__(self, theme_name, theme_data, callback):
        super().__init__()
        self.theme_name = theme_name
        self.callback = callback
        self.setAttribute(Qt.WA_StyledBackground, True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10) 
        layout.setSpacing(5)
        self.btn = QPushButton()
        self.btn.setObjectName("cardImageBtn") 
        self.btn.setFixedSize(60, 90) 
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setStyleSheet(f"border-image: url('{self.theme_name}.png');")
        self.btn.clicked.connect(lambda: self.callback(self.theme_name))
        self.label = QLabel(theme_name)
        self.label.setObjectName("mutedLabel")
        self.label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.btn, alignment=Qt.AlignCenter)
        layout.addWidget(self.label, alignment=Qt.AlignCenter)
        self.set_active(False)
        
    def set_active(self, is_active):
        self.setProperty("active", is_active)
        self.btn.setProperty("active", is_active)
        self.style().unpolish(self)
        self.style().polish(self)
        self.btn.style().unpolish(self.btn)
        self.btn.style().polish(self.btn)

class HistoryItemWidget(QWidget):
    def __init__(self, data, is_last_starred, app_ref):
        super().__init__()
        self.data = data
        self.app_ref = app_ref
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setProperty("active", is_last_starred)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        top_row = QHBoxLayout()
        expr_lbl = QLabel(data['expr'])
        expr_lbl.setObjectName("mutedLabel")
        btn_expr_mr = QPushButton("MR")
        btn_expr_mr.setObjectName("panelBtn")
        btn_expr_mr.setFixedSize(30, 25)
        btn_expr_mr.setToolTip("Recall Expression")
        btn_expr_mr.clicked.connect(lambda: self.app_ref.expression_display.insert(f"({self.data['expr']})"))
        top_row.addWidget(expr_lbl)
        top_row.addStretch()
        top_row.addWidget(btn_expr_mr)
        layout.addLayout(top_row)
        mid_row = QHBoxLayout()
        res_lbl = QLabel(data['res'])
        res_lbl.setObjectName("titleLabel")
        mem_layout = QHBoxLayout()
        mem_layout.setSpacing(4)
        for text, callback in [("MR", self.recall_res), ("M+", self.add_to_mem), ("M-", self.sub_from_mem)]:
            btn = QPushButton(text)
            btn.setObjectName("panelBtn")
            btn.setFixedSize(30, 25)
            btn.clicked.connect(callback)
            mem_layout.addWidget(btn)
        mid_row.addWidget(res_lbl)
        mid_row.addStretch()
        mid_row.addLayout(mem_layout)
        layout.addLayout(mid_row)
        bot_row = QHBoxLayout()
        star_icon = "⭐" if data['starred'] else "☆"
        btn_star = QPushButton(star_icon)
        btn_del = QPushButton("🗑️")
        for btn in [btn_star, btn_del]:
            btn.setObjectName("topBarBtn")
            btn.setFixedSize(25, 25)
            bot_row.addWidget(btn)
        btn_star.clicked.connect(self.toggle_star)
        btn_del.clicked.connect(self.delete_item)
        bot_row.addStretch()
        layout.addLayout(bot_row)

    def recall_res(self): self.app_ref.expression_display.insert(self.data['res'])
    def add_to_mem(self): self.app_ref.process_history_memory_math(self.data['id'], self.data['expr'], "+")
    def sub_from_mem(self): self.app_ref.process_history_memory_math(self.data['id'], self.data['expr'], "-")
    def toggle_star(self): self.app_ref.db.toggle_star(self.data['id']); self.app_ref.refresh_history_ui()
    def delete_item(self): self.app_ref.db.delete_item(self.data['id']); self.app_ref.refresh_history_ui()

class ModeCard(QWidget):
    def __init__(self, mode_name, image_name, callback):
        super().__init__()
        self.mode_name = mode_name
        self.image_name = image_name
        self.setAttribute(Qt.WA_StyledBackground, True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(5)
        self.btn = QPushButton()
        self.btn.setObjectName("cardImageBtn")
        self.btn.setFixedSize(80, 80)
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setStyleSheet(f"border-image: url('{self.image_name}');")
        self.btn.clicked.connect(callback)
        self.label = QLabel(mode_name)
        self.label.setObjectName("mutedLabel")
        self.label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.btn, alignment=Qt.AlignCenter)
        layout.addWidget(self.label, alignment=Qt.AlignCenter)
        self.set_active(False)
        
    def set_active(self, is_active):
        self.setProperty("active", is_active)
        self.btn.setProperty("active", is_active)
        self.style().unpolish(self)
        self.style().polish(self)
        self.btn.style().unpolish(self.btn)
        self.btn.style().polish(self.btn)

class CalculatorApp(QWidget):
    def __init__(self):
        super().__init__()
        self.advanced_columns = 2
        self.engine = MathEngine(is_degrees=True) 
        self.converter_engine = ConverterEngine()
        self.pre_converter_height = None
        self.initialize_themes()
        self.db = HistoryDB()
        self.init_ui()
        self.read_settings()
    def initialize_themes(self):
        self.themes = {
            "Neon Cyber (Default)": {
                "bg_app": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0b091a, stop:0.5 #1a1835, stop:1 #151523)",
                "bg_panel": "#1e2532",
                "bg_hover": "#2b3547",
                "text_main": "#ffffff",
                "text_muted": "#a0aab5",
                "accent": "#00eeff",
                "buttons": {
                    "numberBtn": {"start": "#00E1FF", "end": "#130070", "text": "black"},
                    "operatorBtn": {"start": "#01251C", "end": "#010C8E", "text": "#ffffff"},
                    "equalBtn": {"start": "#010C8E", "end": "#0c5600", "text": "#ffffff"},
                    "clearBtn": {"start": "#5F0000", "end": "#010C8E", "text": "#ffffff"},
                    "advancedBtn": {"start": "#330062", "end": "#000862", "text": "white"},
                    "constantBtn": {"start": "#014030", "end": "#0313C0", "text": "white"}
                }
            },
            "India": {
                "bg_app": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FF9933, stop:0.5 #ffffff, stop:1 #046A38)",
                "bg_panel": "#06038D",
                "bg_hover": "#0A06C0",
                "text_main": "#FF7F00",
                "text_muted": "#0011FF",
                "accent": "#FF9933",
                "buttons": {
                    "numberBtn": {"start": "#06038D", "end": "#0502B7", "text": "white"},
                    "operatorBtn": {"start": "#FF9933", "end": "#FBDDBF", "text": "#06038D"},
                    "equalBtn": {"start": "#046A0B", "end": "#046A38", "text": "white"},
                    "clearBtn": {"start": "#FF7308", "end": "#FF9933", "text": "white"},
                    "advancedBtn": {"start": "#96D7B8", "end": "#138808", "text": "white"},
                    "constantBtn": {"start": "#FBDDBF", "end": "#FF9933", "text": "#06038D"}
                }
            },
            "Midnight Pro": {
                "bg_app": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #121212, stop:0.5 #1e1e1e, stop:1 #121212)",
                "bg_panel": "#202229",
                "bg_hover": "#2a2d34",
                "text_main": "#ffffff",
                "text_muted": "#a0aab5",
                "accent": "#0d7a5b",
                "buttons": {
                    "numberBtn": {"start": "#2a2d34", "end": "#3b3f49", "text": "white"},
                    "operatorBtn": {"start": "#1a5b82", "end": "#103a54", "text": "white"},
                    "equalBtn": {"start": "#0d7a5b", "end": "#074231", "text": "white"},
                    "clearBtn": {"start": "#8a2034", "end": "#52121e", "text": "white"},
                    "advancedBtn": {"start": "#202229", "end": "#17181d", "text": "#a0aab5"},
                    "constantBtn": {"start": "#3a2a59", "end": "#211736", "text": "white"}
                }
            },
            "Dark": {
                "bg_app": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #121212, stop:0.5 #000000, stop:1 #121212)",
                "bg_panel": "#111111",
                "bg_hover": "#222222",
                "text_main": "#ffffff",
                "text_muted": "#888888",
                "accent": "#505051",
                "buttons": {
                    "numberBtn": {"start": "#000000", "end": "#222222", "text": "#ffffff"},
                    "operatorBtn": {"start": "#6c6c6c", "end": "#000000", "text": "white"},
                    "equalBtn": {"start": "#000000", "end": "#003D0A", "text": "white"},
                    "clearBtn": {"start": "#000000", "end": "#52121e", "text": "white"},
                    "advancedBtn": {"start": "#000000", "end": "#505051", "text": "white"},
                    "constantBtn": {"start": "#000000", "end": "#434343", "text": "white"}
                }
            },
            "Cherry Blossom": {
                "bg_app": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2b1a20, stop:0.5 #3d2630, stop:1 #2b1a20)",
                "bg_panel": "#4a2a35",
                "bg_hover": "#6e3f4f",
                "text_main": "#ffffff",
                "text_muted": "#ffb6c1",
                "accent": "#ff1493",
                "buttons": {
                    "numberBtn": {"start": "#ffb6c1", "end": "#ff69b4", "text": "black"},
                    "operatorBtn": {"start": "#8b1a3f", "end": "#4a0a1f", "text": "white"},
                    "equalBtn": {"start": "#ff1493", "end": "#8b0050", "text": "white"},
                    "clearBtn": {"start": "#d62828", "end": "#781010", "text": "white"},
                    "advancedBtn": {"start": "#4a2a35", "end": "#2b161f", "text": "#ffc4d4"},
                    "constantBtn": {"start": "#db7093", "end": "#8a3c5a", "text": "white"}
                }
            }
        }

    def apply_theme(self, theme_name):
        if theme_name not in self.themes: return
        t = self.themes[theme_name]
        self.current_theme_name = theme_name 
        
        if hasattr(self, 'theme_cards'):
            for name, card in self.theme_cards.items():
                card.set_active(name == theme_name)
        
        # --- NEW: Dynamic Master Stylesheet ---
        full_qss = f"""
            QWidget#MainWindow {{ background: {t['bg_app']}; font-family: 'Segoe UI', Arial, sans-serif; }}
            
            /* Text & Labels */
            QLabel {{ color: {t['text_main']}; }}
            QLabel#mutedLabel {{ color: {t['text_muted']}; font-weight: bold; }}
            QLabel#titleLabel {{ color: {t['text_main']}; font-size: 20px; font-weight: bold; }}
            
            /* Displays */
            QLineEdit#displayTop {{ background: transparent; color: {t['text_main']}; border: none; font-weight: bold; }}
            QLineEdit#displayBottom {{ background: transparent; color: {t['text_muted']}; border: none; font-weight: bold; }}
            
            /* General Buttons */
            QPushButton {{ background-color: {t['bg_panel']}; color: {t['text_main']}; border-radius: 15px; font-size: 16px; font-weight: bold; border: none; }}
            QPushButton:hover {{ background-color: {t['bg_hover']}; }}
            
            /* Utility Buttons */
            QPushButton#topBarBtn {{ background: transparent; color: {t['text_main']}; font-weight: bold; border-radius: 0px; }}
            QPushButton#topBarBtn:hover {{ color: {t['accent']}; }}
            QPushButton#tabBtn {{ background: transparent; color: {t['text_muted']}; border-radius: 0px; border-bottom: 2px solid transparent; padding: 5px; }}
            QPushButton#tabBtn:checked {{ color: {t['accent']}; border-bottom: 2px solid {t['accent']}; }}
            QPushButton#panelBtn {{ background: {t['bg_hover']}; color: {t['text_main']}; border-radius: 4px; font-size: 11px; }}
            QPushButton#panelBtn:hover {{ background: {t['accent']}; color: black; }}
            
            /* Navigation Tabs */
            QTabWidget::pane {{ border: none; border-left: 2px solid {t['bg_panel']}; }}
            QTabBar::tab {{ background: transparent; color: {t['text_muted']}; padding: 10px 20px; font-weight: bold; font-size: 14px; margin: 0px; border-radius: 12px; border: 1px solid transparent; }}
            QTabBar::tab:selected {{ color: {t['text_main']}; border: 1px solid {t['accent']}; background-color: {t['accent']}33; }}
            
            /* Dropdowns */
            QComboBox {{ background-color: transparent; color: {t['text_main']}; border-radius: 5px; padding: 4px; font-weight: bold; font-size: 12pt; border: none; }}
            QComboBox::drop-down {{ border: none; width: 0px; }}
            QComboBox::down-arrow {{ image: none; }}
            QComboBox QAbstractItemView {{ background-color: {t['bg_panel']}; color: {t['text_main']}; selection-background-color: {t['accent']}; selection-color: black; border-radius: 8px; font-size: 12pt; outline: 0px; }}
            QComboBox#navDropdown {{ background-color: {t['bg_panel']}; border: 1px solid {t['bg_hover']}; }}
            
            /* Scroll & Tooltips */
            QScrollArea {{ background: transparent; border: none; }}
            QScrollArea#galleryScroll {{ border: 1px solid {t['bg_hover']}; border-radius: 5px; background: {t['bg_panel']}; }}
            QToolTip {{ background-color: {t['bg_panel']}; color: {t['accent']}; border: 1px solid {t['text_muted']}; padding: 4px; border-radius: 4px; }}
            
            /* Panels & Containers */
            QWidget#cardPanel {{ background-color: {t['bg_panel']}; border-radius: 12px; }}
            QWidget#settingsHeader {{ background-color: {t['bg_hover']}; border-bottom: 2px solid {t['bg_panel']}; }}
            QPushButton#settingsSection {{ background-color: {t['bg_panel']}; color: {t['text_main']}; text-align: left; padding: 12px; border-radius: 5px; font-size: 16px; font-weight: bold; }}
            QPushButton#settingsSection:hover {{ background-color: {t['bg_hover']}; }}
            
            /* Interactive Cards */
            HistoryItemWidget {{ background-color: {t['bg_panel']}; border-radius: 8px; margin-bottom: 5px; border: 1px solid transparent; }}
            HistoryItemWidget[active="true"] {{ background-color: {t['accent']}14; border: 1px solid {t['accent']}; }}
            
            ThemeCard, ModeCard {{ background-color: transparent; }}
            ThemeCard[active="true"], ModeCard[active="true"] {{ background-color: {t['accent']}28; border-radius: 12px; }}
            QPushButton#cardImageBtn {{ background-color: {t['bg_panel']}; border: 2px solid {t['bg_panel']}; border-radius: 8px; }}
            QPushButton#cardImageBtn:hover {{ border: 3px solid {t['accent']}; }}
            QPushButton#cardImageBtn[active="true"] {{ border: 3px solid {t['accent']}; }}
        """
        
        # Apply the master stylesheet globally!
        QApplication.instance().setStyleSheet(full_qss)
        
        # Update gradient buttons
        for btn in self.findChildren(AsymmetricalButton):
            role = btn.objectName()
            if role in t["buttons"]:
                c = t["buttons"][role]
                btn.set_colors(c["start"], c["end"], c["text"])

    def read_settings(self):
        settings = QSettings("MouktikPanda", "ScientificCalculator")
        
        # 1. Restore Window Size
        geometry = settings.value("geometry")
        if geometry:
            self.restoreGeometry(geometry)
        else:
            self.resize(300, 450) 
            
        # --- NEW: Restore Saved Theme ---
        # Look for a saved theme, if none exists, use the default
        saved_theme = settings.value("theme", "Neon Cyber (Default)")
        
        # Apply the loaded theme to the entire app
        self.apply_theme(saved_theme)
        # --------------------------------
        hist_mode = int(settings.value("history_mode", 0))
        self.history_mode_combo.blockSignals(True)
        self.history_mode_combo.setCurrentIndex(hist_mode)
        self.history_mode_combo.blockSignals(False)
        self.calc_mode = settings.value("calc_mode", "scientific")
        if self.calc_mode == "standard":
            self.setMinimumWidth(250)
        else:
            self.setMinimumWidth(300)
        self.apply_history_mode()
        # Ensure tracking knows the starting mode
        self.active_system_mode = "Standard" if self.calc_mode == "standard" else "Scientific"

    def closeEvent(self, event):
        settings = QSettings("MouktikPanda", "ScientificCalculator")
        
        # Save the current window size and position
        settings.setValue("geometry", self.saveGeometry())
        
        # --- NEW: Save the currently selected theme ---
        settings.setValue("theme", getattr(self, 'current_theme_name', "Neon Cyber (Default)"))
        # ----------------------------------------------
        settings.setValue("history_mode", self.history_mode_combo.currentIndex())
        settings.setValue("calc_mode", getattr(self, 'calc_mode', "scientific"))
        if hasattr(self, 'converter_view'):
            self.converter_view.save_current_state()
        super().closeEvent(event)

    # --- ADVANCED RESPONSIVE LOGIC ---
    def resizeEvent(self, event):
        if event is not None:
            super().resizeEvent(event)
        if not hasattr(self, 'numpad_wide_widget'): return
        
        w = self.width()
        
        mode_calc = getattr(self, 'calc_mode', "scientific")
        
        # --- NEW: Standard Mode vs Scientific Mode Layout Handling ---
        if mode_calc == "standard":
            self.left_panel.hide()
            self.ribbon_widget.hide()
            self.numpad_narrow_widget.hide()
            self.numpad_wide_widget.hide()
            self.numpad_standard_widget.show()
            if hasattr(self, 'main_clear_btn'): 
                self.main_clear_btn.hide()
        else:
            self.left_panel.show()
            self.numpad_standard_widget.hide()
            if hasattr(self, 'main_clear_btn'): 
                self.main_clear_btn.show()
            # Normal Narrow vs Wide logic for Scientific Mode
            if w > 400:
                self.ribbon_widget.hide()
                self.constants_narrow_widget.hide()
                self.numpad_narrow_widget.hide()
                self.numpad_wide_widget.show()
            else:
                self.ribbon_widget.show()
                self.constants_narrow_widget.show()
                self.numpad_narrow_widget.show()
                self.numpad_wide_widget.hide()

        mode_history = getattr(self, 'history_mode_combo', None)
        mode_idx = mode_history.currentIndex() if mode_history else 0

        # Split Screen Sidebar vs Narrow Routing (900px Boundary)
        if w > 900:
            if hasattr(self, 'btn_convert'): self.btn_convert.hide()
            if hasattr(self, 'btn_history'): self.btn_history.hide()

            if hasattr(self, 'history_window') and self.history_window.isVisible():
                self.history_window.hide()

            if self.side_panel.indexOf(self.converter_view) == -1:
                self.side_panel.addTab(self.converter_view, "Converter")
            
            if self.side_panel.indexOf(self.history_view) == -1:
                self.side_panel.insertTab(0, self.history_view, "History")

            self.side_panel.show()
            self.top_tabs_widget.hide()
            
            self.main_stack.setCurrentWidget(self.calc_page)
            self.calc_bottom_stack.setCurrentWidget(self.buttons_page)
                
            self.btn_tab_calc.setChecked(True)
            self.btn_tab_conv.setChecked(False)
            if hasattr(self, 'btn_tab_hist'): self.btn_tab_hist.setChecked(False)
        else:
            if hasattr(self, 'btn_convert'): self.btn_convert.show()
            if hasattr(self, 'btn_history'): self.btn_history.show()

            self.side_panel.hide()
            
            if self.main_stack.indexOf(self.converter_view) == -1:
                self.main_stack.addWidget(self.converter_view)
                
            if mode_idx == 0:
                if self.calc_bottom_stack.indexOf(self.history_view) == -1:
                    self.calc_bottom_stack.addWidget(self.history_view)
            elif mode_idx == 1:
                if self.main_stack.indexOf(self.history_view) == -1:
                    self.main_stack.addWidget(self.history_view)
            
    def build_history_view(self):
        self.history_view = QWidget()
        hist_layout = QVBoxLayout(self.history_view)
        hist_layout.setContentsMargins(5, 10, 5, 10)
        
        # History Controls
        controls_layout = QHBoxLayout()
        
        self.history_filter = QComboBox()
        self.history_filter.addItems(["All History", "Starred (Memory)"])
        self.history_filter.currentIndexChanged.connect(self.refresh_history_ui)
        controls_layout.addWidget(self.history_filter)
        
        btn_unstar_all = QPushButton("Unstar All")
        btn_clear_all = QPushButton("Clear All")
        for btn in [btn_unstar_all, btn_clear_all]:
            btn.setObjectName("panelBtn")
            controls_layout.addWidget(btn)
            
        btn_unstar_all.clicked.connect(self.unstar_all_history)
        btn_clear_all.clicked.connect(self.clear_all_history)
        
        hist_layout.addLayout(controls_layout)
        
        # Scroll Area for Items
        self.history_scroll = QScrollArea()
        self.history_scroll.setWidgetResizable(True)
        
        self.history_content = QWidget()
        self.history_content_layout = QVBoxLayout(self.history_content)
        self.history_content_layout.setAlignment(Qt.AlignTop)
        
        self.history_scroll.setWidget(self.history_content)
        hist_layout.addWidget(self.history_scroll)
        
        # Initial Load
        self.refresh_history_ui()

    def refresh_history_ui(self):
        # Clear existing widgets
        for i in reversed(range(self.history_content_layout.count())): 
            self.history_content_layout.itemAt(i).widget().setParent(None)
            
        only_starred = self.history_filter.currentIndex() == 1
        items = self.db.get_history(only_starred=only_starred)
        last_starred = self.db.get_last_starred()
        last_starred_id = last_starred['id'] if last_starred else None
        
        for item in items:
            is_active_memory = (item['id'] == last_starred_id)
            widget = HistoryItemWidget(item, is_active_memory, self)
            self.history_content_layout.addWidget(widget)

    def unstar_all_history(self):
        self.db.unstar_all()
        self.refresh_history_ui()
        
    def clear_all_history(self):
        self.db.clear_all()
        self.refresh_history_ui()

    # --- MAIN MEMORY & STAR LOGIC ---
    def get_current_display_value(self):
        """Safely gets the number currently presented to the user."""
        if getattr(self, 'is_result_state', False):
            return self.result_display.text()
        res = self.engine.calculate(self.expression_display.text())
        return str(res)

    def on_main_star_click(self):
        expr_text = self.expression_display.text().strip()
        
        # --- NEW: Ignore clicks if the box is completely empty ---
        if not expr_text and not getattr(self, 'is_result_state', False):
            return 
            
        if getattr(self, 'is_result_state', False) and hasattr(self, 'last_evaluated_id'):
            # It's already calculated and saved, just star it!
            self.db.toggle_star(self.last_evaluated_id, force_star=True)
        else:
            # Not calculated yet. Evaluate, force formatting, save, and star!
            self.evaluate_dynamic(expr_text, force=True)
            res = self.result_display.text()
            
            # --- NEW: Ensure we don't save blank results ---
            if not res.startswith("Error") and res: 
                self.last_evaluated_id = self.db.add_item(expr_text, res, starred=True)
                self.set_result_formatting()
                self.is_result_state = True
        self.refresh_history_ui()

    def on_main_mr(self):
        last_starred = self.db.get_last_starred()
        if last_starred:
            self.expression_display.insert(last_starred['res'])

    def on_main_m_plus(self):
        last_starred = self.db.get_last_starred()
        if last_starred:
            # Changed 'res' to 'expr'
            self.process_history_memory_math(last_starred['id'], last_starred['expr'], "+")

    def on_main_m_minus(self):
        last_starred = self.db.get_last_starred()
        if last_starred:
            # Changed 'res' to 'expr'
            self.process_history_memory_math(last_starred['id'], last_starred['expr'], "-")

    def process_history_memory_math(self, db_id, current_expr, operation):
        """Appends the new math to the expression, calculates it, and saves both."""
        val_to_apply = self.get_current_display_value()
        if val_to_apply.startswith("Error"): return
        
        # 1. Stitch the strings together (e.g. "5^2" + "+" + "4" -> "5^2+4")
        new_expr = f"({current_expr}){operation}({val_to_apply})"
        
        # 2. Evaluate the new combined expression
        new_res = self.engine.calculate(new_expr)
        
        # 3. Update BOTH the expression and result in the database
        if not str(new_res).startswith("Error"):
            self.db.update_item(db_id, new_expr, str(new_res))
            self.refresh_history_ui()

    def init_ui(self):
        self.setObjectName("MainWindow")
        self.setWindowTitle("Scientific Calculator")
        self.setMinimumSize(300, 420)

        # ROOT LAYOUT
        self.window_stack = QStackedWidget()
        
        # Set the main layout of the physical window to just hold the stack
        master_layout = QVBoxLayout(self)
        master_layout.setContentsMargins(0, 0, 0, 0)
        master_layout.addWidget(self.window_stack)

        # Build a container for the ENTIRE calculator
        self.calculator_base_widget = QWidget()
        self.root_layout = QHBoxLayout(self.calculator_base_widget)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)

        # -------------------------------------------------------------
        # ISOLATED VIEWS (Built modularly so they can be moved around)
        # -------------------------------------------------------------
        self.build_history_view()

        self.converter_view = ConverterUI(self.converter_engine, AsymmetricalButton, ResponsiveDisplay)
        # -------------------------------------------------------------
        # LEFT MASTER WIDGET (Contains Tabs, Calculator, and Stacks)
        # -------------------------------------------------------------
        self.left_master = QWidget()
        self.left_master_layout = QVBoxLayout(self.left_master)
        self.left_master_layout.setContentsMargins(10, 10, 10, 10)
        
        # TOP TABS (Hidden by Default)
        self.top_tabs_widget = QWidget()
        top_tabs_layout = QHBoxLayout(self.top_tabs_widget)
        top_tabs_layout.setContentsMargins(0,0,0,0)
        
        self.btn_tab_calc = QPushButton("Calculator")
        self.btn_tab_hist = QPushButton("History")
        self.btn_tab_conv = QPushButton("Converter")
        for btn in [self.btn_tab_calc, self.btn_tab_conv]:
            btn.setObjectName("tabBtn")
            btn.setCheckable(True)
        
        self.btn_tab_calc.setChecked(True)
        self.btn_tab_calc.clicked.connect(self.open_calculator)
        self.btn_tab_hist.clicked.connect(self.open_history_tab) # <--- NEW WIRING
        self.btn_tab_conv.clicked.connect(self.open_converter)
        
        top_tabs_layout.addWidget(self.btn_tab_calc)
        top_tabs_layout.addWidget(self.btn_tab_hist) # <--- ADDED TO LAYOUT
        top_tabs_layout.addWidget(self.btn_tab_conv)
        self.top_tabs_widget.hide()
        
        self.left_master_layout.addWidget(self.top_tabs_widget)

        # MAIN STACK (Swaps between Calculator UI and Converter Tab UI)
        self.main_stack = QStackedWidget()
        self.calc_page = QWidget()
        calc_page_layout = QVBoxLayout(self.calc_page)
        calc_page_layout.setContentsMargins(0,0,0,0)

        # 1. TOP UTILITY BAR
        top_bar = QHBoxLayout()
        
        self.btn_history = QPushButton() 
        self.btn_history.setFixedSize(30, 30) # Adjust size to fit your top bar
        self.btn_history.setCursor(Qt.PointingHandCursor)
        self.btn_history.setStyleSheet("""
            QPushButton {
                border-image: url("history_icon.png");
                background: transparent;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.1);
                border-radius: 5px;
            }
        """)
        self.btn_history.clicked.connect(self.toggle_history) # <--- Wired Up
        top_bar.addWidget(self.btn_history)
        top_bar.addSpacing(10) 
        self.btn_convert = QPushButton()
        self.btn_convert.setFixedSize(30, 30) # Adjust size to fit your top bar
        self.btn_convert.setCursor(Qt.PointingHandCursor)
        self.btn_convert.setStyleSheet("""
            QPushButton {
                border-image: url("converter_icon.png");
                background: transparent;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.1);
                border-radius: 5px;
            }
        """)
        self.btn_convert.clicked.connect(self.open_converter) # <--- Wired Up
        top_bar.addWidget(self.btn_convert)
                
        top_bar.addStretch()

        self.btn_mr = QPushButton("MR")
        self.btn_m_plus = QPushButton("M+")
        self.btn_m_minus = QPushButton("M-")
        
        for btn in [self.btn_mr, self.btn_m_plus, self.btn_m_minus]:
            btn.setObjectName("topBarBtn")
            btn.setStyleSheet("font-size: 14px; padding: 2px 6px;") # Slightly smaller font for neatness
            top_bar.addWidget(btn)
        self.btn_mr.clicked.connect(self.on_main_mr)
        self.btn_m_plus.clicked.connect(self.on_main_m_plus)
        self.btn_m_minus.clicked.connect(self.on_main_m_minus)
        
        self.btn_main_star = QPushButton("⭐")
        self.btn_main_star.setObjectName("topBarBtn")
        self.btn_main_star.setStyleSheet("font-size: 16px; border: none; background: transparent;")
        self.btn_main_star.clicked.connect(self.on_main_star_click)
        top_bar.addWidget(self.btn_main_star)

        # Wire the Settings Button
        self.btn_settings = QPushButton("⚙️")
        self.btn_settings.setObjectName("topBarBtn")
        self.btn_settings.clicked.connect(self.open_settings)
        top_bar.addWidget(self.btn_settings)
        calc_page_layout.addLayout(top_bar)

        # 2. DUAL DISPLAY AREA
        self.expression_display = ResponsiveDisplay("", size_ratio=0.55)
        self.expression_display.setPlaceholderText("Expression")
        self.expression_display.setAlignment(Qt.AlignRight)
        self.expression_display.setReadOnly(False)
        self.expression_display.setMinimumHeight(40)
        self.expression_display.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.expression_display.setObjectName("displayTop")
        self.expression_display.textChanged.connect(self.evaluate_dynamic)
        calc_page_layout.addWidget(self.expression_display)

        result_row = QHBoxLayout()
        self.main_clear_btn = AsymmetricalButton("C", color_start="#5F0000", color_end="#010C8E", text_color="#ffffff")
        self.main_clear_btn.setObjectName("clearBtn")
        self.main_clear_btn.setMinimumWidth(50)
        self.main_clear_btn.setMinimumHeight(50)
        self.main_clear_btn.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        self.main_clear_btn.clicked.connect(self.on_button_click)
        
        self.result_display = ResponsiveDisplay("", size_ratio=0.45)
        self.result_display.setPlaceholderText("Result")
        self.result_display.setAlignment(Qt.AlignRight)
        self.result_display.setReadOnly(True)
        self.result_display.setMinimumHeight(40)
        self.result_display.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.result_display.setObjectName("displayBottom")

        result_row.addWidget(self.main_clear_btn)
        result_row.addWidget(self.result_display)
        calc_page_layout.addLayout(result_row)

        # -------------------------------------------------------------
        # BOTTOM STACK (Swaps between the Buttons and the History view)
        # -------------------------------------------------------------
        self.calc_bottom_stack = QStackedWidget()
        self.buttons_page = QWidget()
        buttons_layout = QVBoxLayout(self.buttons_page)
        buttons_layout.setContentsMargins(0,0,0,0)

        # RIBBON (Shown only in Narrow Mode)
        self.ribbon_widget = QWidget()
        ribbon_layout = QHBoxLayout(self.ribbon_widget)
        ribbon_layout.setContentsMargins(0,0,0,0)
        for op in ["(", ")", "÷", "×", "⌫"]:
            btn = AsymmetricalButton(op, color_start="#01251C", color_end="#010C8E", text_color="#ffffff")
            btn.clicked.connect(self.on_button_click)
            if(op in "()"):
                btn.setMinimumWidth(59)
            btn.setObjectName("operatorBtn")
            btn.setMinimumHeight(40)
            ribbon_layout.addWidget(btn)
        buttons_layout.addWidget(self.ribbon_widget)

        bottom_split = QHBoxLayout()

        # LEFT PANEL (Constants + Advanced)
        self.left_panel = QWidget()
        left_panel_layout = QVBoxLayout(self.left_panel)
        left_panel_layout.setContentsMargins(0, 0, 0, 0)
        left_panel_layout.setSpacing(1)

        # CONSTANTS (Shown only in Narrow Mode)
        self.constants_narrow_widget = QWidget()
        constants_grid = QGridLayout(self.constants_narrow_widget)
        constants_grid.setContentsMargins(0,0,0,0)
        constants_grid.setSpacing(2)
        
        self.deg_rad_narrow = AsymmetricalButton("Deg", color_start="#014030", color_end="#0313C0", text_color="#ffffff")
        self.deg_rad_narrow.setObjectName("constantBtn")
        self.deg_rad_narrow.setCheckable(True)
        self.deg_rad_narrow.toggled.connect(self.on_deg_rad_toggle)

        btn_comma = AsymmetricalButton(",", color_start="#01251C", color_end="#010C8E", text_color="#ffffff")
        btn_pi = AsymmetricalButton("π", color_start="#010C8E", color_end="#01251C", text_color="white")
        btn_e = AsymmetricalButton("e", color_start="#010C8E", color_end="#01251C", text_color="white")
        btn_comma.setObjectName("constantBtn")
        btn_pi.setObjectName("constantBtn")
        btn_e.setObjectName("constantBtn")

        for btn in [btn_comma, btn_pi, btn_e]:
            btn.clicked.connect(self.on_button_click)

        constants_grid.addWidget(btn_comma, 0, 0)
        constants_grid.addWidget(self.deg_rad_narrow, 0, 1)
        constants_grid.addWidget(btn_pi, 1, 0)
        constants_grid.addWidget(btn_e, 1, 1)

        for btn in [btn_comma, self.deg_rad_narrow, btn_pi, btn_e]:
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            btn.setMinimumHeight(30)
            
        left_panel_layout.addWidget(self.constants_narrow_widget)

        # Advanced Functions Dropdown & Scroll Area
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_widget = QWidget()
        self.scroll_widget.setStyleSheet("background: transparent;")
        
        self.scroll_layout = QVBoxLayout(self.scroll_widget)
        self.scroll_layout.setContentsMargins(5, 5, 5, 5)
        self.scroll_layout.setSpacing(5)
        
        self.scroll_area.setWidget(self.scroll_widget)
        self.category_dropdown = QComboBox()
        self.category_dropdown.setObjectName("navDropdown")
        self.category_dropdown.setMinimumHeight(28)
        self.category_dropdown.currentTextChanged.connect(self.scroll_to_category)
        
        self.populate_advanced_buttons()
        
        left_panel_layout.addWidget(self.category_dropdown)
        left_panel_layout.addWidget(self.scroll_area)
        self.scroll_area.verticalScrollBar().valueChanged.connect(self.on_scroll_update_dropdown)

        # RIGHT PANEL (Numpads)
        right_panel = QWidget()
        right_panel_layout = QVBoxLayout(right_panel)
        right_panel_layout.setContentsMargins(0, 0, 0, 0)
        right_panel_layout.setSpacing(0)

        # NARROW NUMPAD
        self.numpad_narrow_widget = QWidget()
        narrow_grid = QGridLayout(self.numpad_narrow_widget)
        narrow_grid.setContentsMargins(0, 0, 0, 0)
        narrow_grid.setSpacing(2)
        numpad_narrow = [
            ['^', '-', '+'],
            ['7', '8', '9'],
            ['4', '5', '6'],
            ['1', '2', '3'],
            ['.', '0', '=']
        ]
        self._build_grid(narrow_grid, numpad_narrow)
        right_panel_layout.addWidget(self.numpad_narrow_widget)

        # WIDE NUMPAD
        self.numpad_wide_widget = QWidget()
        wide_grid = QGridLayout(self.numpad_wide_widget)
        wide_grid.setContentsMargins(0, 0, 0, 0)
        wide_grid.setSpacing(2)
        
        self.deg_rad_wide = AsymmetricalButton("Deg", color_start="#014030", color_end="#0313C0", text_color="#ffffff")
        self.deg_rad_wide.setObjectName("constantBtn")
        self.deg_rad_wide.setCheckable(True)
        self.deg_rad_wide.toggled.connect(self.on_deg_rad_toggle)

        numpad_wide = [
            [self.deg_rad_wide, "π", "e", "⌫"],
            [",", "(", ")", "÷"],
            ["7", "8", "9", "×"],
            ["4", "5", "6", "-"],
            ["1", "2", "3", "+"],
            [".", "0", "^", "="]
        ]
        self._build_grid(wide_grid, numpad_wide)
        right_panel_layout.addWidget(self.numpad_wide_widget)

        # Assemble Bottom Layers
        bottom_split.addWidget(self.left_panel, stretch=2)
        bottom_split.addWidget(right_panel, stretch=3)
        buttons_layout.addLayout(bottom_split)
        
        self.calc_bottom_stack.addWidget(self.buttons_page)
        calc_page_layout.addWidget(self.calc_bottom_stack)
        self.main_stack.addWidget(self.calc_page)
        
        self.left_master_layout.addWidget(self.main_stack)
        self.root_layout.addWidget(self.left_master, stretch=1)

        # STANDARD NUMPAD
        self.numpad_standard_widget = QWidget()
        standard_grid = QGridLayout(self.numpad_standard_widget)
        standard_grid.setContentsMargins(0, 0, 0, 0)
        standard_grid.setSpacing(2)
        
        numpad_standard = [
            ['%', '1/x', 'C', '⌫'],
            ['√', '(', ')', '÷'],
            ['7', '8', '9', '×'],
            ['4', '5', '6', '-'],
            ['1', '2', '3', '+'],
            ['.', '0', '^', '=']
        ]
        self._build_grid(standard_grid, numpad_standard)
        right_panel_layout.addWidget(self.numpad_standard_widget)

        # -------------------------------------------------------------
        # RIGHT SIDEBAR (Only Visible when Width > 900px)
        # -------------------------------------------------------------
        self.side_panel = QTabWidget()
        self.side_panel.setMinimumWidth(300)
        self.side_panel.setMaximumWidth(400)
        self.side_panel.hide()
        self.root_layout.addWidget(self.side_panel)
        self.window_stack.addWidget(self.calculator_base_widget)
        
        self.build_settings_view()
        self.window_stack.addWidget(self.settings_view)

        # --- THE DESIGN (QSS) ---
        
        self.resizeEvent(None)
        self.set_normal_formatting()
        QShortcut(QKeySequence("Return"), self, self.trigger_equal)
        QShortcut(QKeySequence("Enter"), self, self.trigger_equal)
        QShortcut(QKeySequence("Esc"), self, self.trigger_clear)

    # --- NAVIGATION METHODS ---
    def apply_history_mode(self, index=None):
        """Instantly updates the UI layout when the settings dropdown is changed."""
        mode = self.history_mode_combo.currentIndex()
        
        # Only show the History tab button if "Tabbed" mode is selected
        if hasattr(self, 'btn_tab_hist'):
            self.btn_tab_hist.setVisible(mode == 1)
            
        # Force the UI to instantly recalculate and teleport the history_view to the right place
        self.resizeEvent(None)

    def open_history_tab(self):
        """Used when the top 'History' tab is clicked in narrow Tabbed mode."""
        self.btn_tab_calc.setChecked(False)
        self.btn_tab_conv.setChecked(False)
        self.btn_tab_hist.setChecked(True)
        
        if self.main_stack.indexOf(self.history_view) == -1:
            self.main_stack.addWidget(self.history_view)
        self.main_stack.setCurrentWidget(self.history_view)

    def toggle_history(self):
        """Called when the 'History' button in the top utility bar is clicked."""
        
        # Override: Always use Side Panel when window is wide
        if self.width() > 900:
            if self.side_panel.indexOf(self.history_view) == -1:
                self.side_panel.insertTab(0, self.history_view, "History")
            self.side_panel.show()
            self.side_panel.setCurrentWidget(self.history_view)
            return

        # Otherwise, fall back to whatever the user set in Settings
        mode = self.history_mode_combo.currentIndex()
        
        if mode == 0:
            if self.calc_bottom_stack.indexOf(self.history_view) == -1:
                self.calc_bottom_stack.addWidget(self.history_view)
            
            if self.calc_bottom_stack.currentWidget() == self.history_view:
                self.calc_bottom_stack.setCurrentWidget(self.buttons_page)
            else:
                self.calc_bottom_stack.setCurrentWidget(self.history_view)
                
        elif mode == 1:
            self.top_tabs_widget.show()
            self.open_history_tab()

    def open_calculator(self):
        if self.main_stack.currentWidget() == self.converter_view:
            if self.pre_converter_height and self.pre_converter_height < 500:
                self.resize(self.width(), self.pre_converter_height)
            
            # Reset the memory
            self.pre_converter_height = None
            
        # 2. Switch the view
        self.main_stack.setCurrentWidget(self.calc_page)
        
        # (Keep your existing code here that highlights the active tab button)
        self.btn_tab_calc.setChecked(True)
        self.btn_tab_conv.setChecked(False)
        # Track whether Standard or Scientific is active
        self.active_system_mode = "Standard" if getattr(self, 'calc_mode', 'scientific') == "standard" else "Scientific"
        
        self.main_stack.setCurrentWidget(self.calc_page)
        self.btn_tab_calc.setChecked(True)
        self.btn_tab_conv.setChecked(False)
        if hasattr(self, 'btn_tab_hist'): self.btn_tab_hist.setChecked(False)
        self.top_tabs_widget.hide() 

    def open_converter(self):
        # Track that Converter is active
        if self.main_stack.currentWidget() != self.converter_view:
            self.pre_converter_height = self.height()
            
            # 2. Force the window to be at least 500px tall
            if self.height() < 500:
                self.resize(self.width(), 500)
                
        # 3. Switch the view
        self.main_stack.setCurrentWidget(self.converter_view)
        
        # (Keep your existing code here that highlights the active tab button)
        self.btn_tab_conv.setChecked(True)
        self.btn_tab_calc.setChecked(False)
        self.active_system_mode = "Converter"
        
        if self.width() > 900:
            if self.side_panel.indexOf(self.converter_view) == -1:
                self.side_panel.addTab(self.converter_view, "Converter")
            self.side_panel.setCurrentWidget(self.converter_view)
        else:
            self.top_tabs_widget.show()
            self.btn_tab_calc.setChecked(False)
            self.btn_tab_conv.setChecked(True)
            if hasattr(self, 'btn_tab_hist'): self.btn_tab_hist.setChecked(False)
            
            if self.main_stack.indexOf(self.converter_view) == -1:
                self.main_stack.addWidget(self.converter_view)
            self.main_stack.setCurrentWidget(self.converter_view)

    def build_settings_view(self):
        self.settings_view = QWidget()
        
        layout = QVBoxLayout(self.settings_view)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # STICKY HEADER
        header = QWidget()
        header.setObjectName("settingsHeader")
        header_layout = QHBoxLayout(header)
        
        back_btn = QPushButton("← Back")
        back_btn.setObjectName("topBarBtn")
        back_btn.clicked.connect(self.close_settings)
        
        title_label = QLabel("Settings")
        title_label.setObjectName("titleLabel")
        title_label.setAlignment(Qt.AlignCenter)
        
        # Formatting to keep the title perfectly centered
        header_layout.addWidget(back_btn, alignment=Qt.AlignLeft)
        header_layout.addStretch()
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        dummy = QWidget()
        dummy.setMinimumWidth(back_btn.sizeHint().width())
        header_layout.addWidget(dummy)
        
        layout.addWidget(header)
        # SCROLLABLE CONTENT
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setContentsMargins(15, 15, 15, 15)
        scroll_layout.setSpacing(10)
        
        # --- NEW: TOP MODE SELECTION ICONS ---
        # --- NEW: TOP MODE SELECTION ICONS ---
        mode_label = QLabel("Mode Selection:")
        mode_label.setObjectName("mutedLabel")
        scroll_layout.addWidget(mode_label)

        mode_grid = QHBoxLayout() # Switched to HBox to let them space evenly
        mode_grid.setSpacing(10)
        mode_grid.setContentsMargins(0, 0, 0, 0)

        # Build them as properties so we can highlight them later
        self.mode_card_std = ModeCard("Standard", "standard.png", self.set_mode_standard)
        self.mode_card_sci = ModeCard("Scientific", "scientific.png", self.set_mode_scientific)
        self.mode_card_cnv = ModeCard("Converter", "converter.png", self.set_mode_converter)

        mode_grid.addWidget(self.mode_card_std)
        mode_grid.addWidget(self.mode_card_sci)
        mode_grid.addWidget(self.mode_card_cnv)

        scroll_layout.addLayout(mode_grid)
        # -------------------------------------
        # -------------------------------------
        
        # 1. Appearance Section
        appearance_sec = CollapsibleSection("Appearance")
        
        theme_label = QLabel("Select Theme:")
        theme_label.setObjectName("mutedLabel")
        appearance_sec.content_layout.addWidget(theme_label)
        
        # --- NEW: Build a gallery grid of Theme Cards ---
        theme_grid_widget = QWidget()
        theme_grid = QGridLayout(theme_grid_widget)
        theme_grid.setContentsMargins(0, 0, 0, 0)
        theme_grid.setSpacing(15)
        
        self.theme_cards = {}
        row, col = 0, 0
        for name, data in self.themes.items():
            card = ThemeCard(name, data, self.apply_theme)
            self.theme_cards[name] = card
            theme_grid.addWidget(card, row, col)
            
            # Put 2 cards in every row
            col += 1
            if col > 1: 
                col = 0
                row += 1
        theme_gallery_scroll = QScrollArea()
        theme_gallery_scroll.setWidgetResizable(True)
        # Force the box to stay this height, no matter how many themes you add!
        theme_gallery_scroll.setFixedHeight(260) 
        theme_gallery_scroll.setObjectName("galleryScroll")
        theme_gallery_scroll.setWidget(theme_grid_widget)
        # ------------------------------------------------------------------
        
        appearance_sec.content_layout.addWidget(theme_label)
        appearance_sec.content_layout.addWidget(theme_gallery_scroll) # <--- Add the scroll box, not the raw grid
        scroll_layout.addWidget(appearance_sec)

        # 2. Others Section
        others_sec = CollapsibleSection("Others")
        history_label = QLabel("History View Mode:")
        history_label.setObjectName("mutedLabel")
        
        self.history_mode_combo = QComboBox()
        self.history_mode_combo.addItems(["In-Place (Replaces buttons)", "Tabbed / Side Panel"])
        self.history_mode_combo.setObjectName("navDropdown")
        self.history_mode_combo.setMinimumHeight(35)
        self.history_mode_combo.currentIndexChanged.connect(self.apply_history_mode)
        
        others_sec.content_layout.addWidget(history_label)
        others_sec.content_layout.addWidget(self.history_mode_combo)
        scroll_layout.addWidget(others_sec)
        
        scroll_layout.addStretch()
        scroll.setWidget(scroll_widget)
        layout.addWidget(scroll)

    def open_settings(self):
        # 1. Memorize the current exact dimensions before changing them
        self.pre_settings_min_width = self.minimumWidth()
        self.pre_settings_width = self.width()

        # 2. Expand the window so the Settings menu fits perfectly
        self.setMinimumWidth(390)
        if self.width() < 390:
            self.resize(390, self.height())

        # Apply the current highlights instantly
        if hasattr(self, 'mode_card_std'):
            mode = getattr(self, 'active_system_mode', "Scientific")
            self.mode_card_std.set_active(mode == "Standard")
            self.mode_card_sci.set_active(mode == "Scientific")
            self.mode_card_cnv.set_active(mode == "Converter")
            
        # Flip the window to the Settings Page
        self.window_stack.setCurrentWidget(self.settings_view)

    def close_settings(self):
        # 1. Flip the window back to the Calculator Page
        self.window_stack.setCurrentWidget(self.calculator_base_widget)
        
        # 2. Restore the original minimum constraints (250 or 300)
        if hasattr(self, 'pre_settings_min_width'):
            self.setMinimumWidth(self.pre_settings_min_width)
            
        # 3. Shrink the actual window back to what it was (e.g., 320)
        if hasattr(self, 'pre_settings_width'):
            self.resize(self.pre_settings_width, self.height())

    # ... [Keep your _build_grid, populate_advanced_buttons, scroll logic, deg/rad logic, and evaluation exactly as they were] ...
    def _build_grid(self, layout, map_array):
        for row, items in enumerate(map_array):
            for col, item in enumerate(items):
                if isinstance(item, str):
                    if item in ["C"]:
                        role = "clearBtn"
                    elif item in ["(", ")", "÷", "×", "-", "+", "^","⌫","%", "1/x", "√"]:
                        role = "operatorBtn"
                    elif item == "=":
                        role = "equalBtn"
                    elif item in [",", "π", "e"]:
                        role = "constantBtn"
                    else:
                        role = "numberBtn"
                    
                    # We create the button with dummy colors, because apply_theme will override them instantly!
                    # We create the button with dummy colors, because apply_theme will override them instantly!
                    btn = AsymmetricalButton(item, color_start="#000", color_end="#000")
                    btn.setObjectName(role)
                    
                    # --- NEW: Assign Popup Menus to 0 and ^ ---
                    if item == "0":
                        # 0 is always at the bottom, so force it down
                        btn.set_popup_options(["00", "000"], self.on_button_click, direction="down")
                    elif item == "^":
                        # If ^ is drawn in row 0 (narrow layout), open UP. Otherwise, open DOWN.
                        direction = "up" if row == 0 else "down"
                        btn.set_popup_options(["^2", "^3", "^4", "^5"], self.on_button_click, direction=direction)

                    btn.clicked.connect(self.on_button_click)
                else:
                    btn = item
                btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
                btn.setMinimumHeight(40)
                layout.addWidget(btn, row, col)

    def populate_advanced_buttons(self):
        categories = {
            "Basic": ['√', '∛','!', '%','|x|','mod'],
            "Trigonometry": ['sin', 'cos', 'tan', 'sec', 'csc', 'cot'],
            "Inverse Trig": ['asin', 'acos', 'atan', 'asec', 'acsc', 'acot'],
            "Log & Exp": ['log', 'ln', 'log2', 'exp'],
            "Roots & Algebra": ['nrt', 'root', 'disc', ],
            "Rounding & Misc": ['apx', 'sgn', 'ceil', 'floor', 'random'],
            "Stats & Sets": ['avg', 'med', 'mode', 'count', 'min', 'max', 'sum', 'prdct'],
            "Combinatorics": ['P', 'C'],
            "Progressions": ['APn', 'APs', 'GPn', 'GPs'],
            "Hyperbolic": ['sinh', 'cosh', 'tanh', 'asinh', 'acosh', 'atanh'],
            "CS & AI": ['gcd', 'lcm', 'sigmoid', 'relu'],
            "Special": ['gamma', 'erf']
        }
        tooltips = {
            'sin': 'Sine', 'cos': 'Cosine', 'tan': 'Tangent',
            'asin': 'Inverse Sine', 'acos': 'Inverse Cosine', 'atan': 'Inverse Tangent',
            'sec': 'Secant', 'csc': 'Cosecant', 'cot': 'Cotangent',
            'asec': 'Inverse Secant', 'acsc': 'Inverse Cosecant', 'acot': 'Inverse Cotangent',
            'log': 'Base-10 Logarithm', 'ln': 'Natural Logarithm', 'log2': 'Base-2 Logarithm', 'exp': 'Exponential (e^x)',
            '√': 'Square Root', '∛': 'Cube Root', 'nrt': 'Nth Root (nrt(n, x))', 'root': 'Quadratic Root', 'disc': 'Discriminant',
            'mod': 'Modulo (Remainder)', '|x|': 'Absolute Value',
            '!': 'Factorial', '%': 'Percentage', 'apx': 'Approximate/Round', 'sgn': 'Sign (-1, 0, 1)',
            'ceil': 'Round Up', 'floor': 'Round Down', 'random': 'Random Number',
            'avg': 'Average/Mean', 'med': 'Median', 'mode': 'Mode', 'count': 'Item Count',
            'min': 'Minimum Value', 'max': 'Maximum Value', 'sum': 'Sum of Values', 'prdct': 'Product of Values',
            'APn': 'Nth term of AP', 'APs': 'Sum of AP', 'GPn': 'Nth term of GP', 'GPs': 'Sum of GP',
            'gcd': 'Greatest Common Divisor', 'lcm': 'Least Common Multiple',
            'sigmoid': 'Sigmoid Activation Function', 'relu': 'ReLU Activation Function',
            'sinh': 'Hyperbolic Sine', 'cosh': 'Hyperbolic Cosine', 'tanh': 'Hyperbolic Tangent',
            'asinh': 'Inverse Hyp. Sine', 'acosh': 'Inverse Hyp. Cosine', 'atanh': 'Inverse Hyp. Tangent',
            'gamma': 'Gamma Function', 'erf': 'Error Function', 'P': 'Permutations (nPr)', 'C': 'Combinations (nCr)'
        }
        self.category_labels = {}
        
        self.category_dropdown.blockSignals(True)
        self.category_dropdown.clear()
        for category_name, funcs in categories.items():
            self.category_dropdown.addItem(category_name)
            heading = QLabel(category_name) 
            heading.setStyleSheet("color: #a0aab5; font-weight: bold; font-size: 13px; padding-top: 5px; padding-bottom: 2px;")
            heading.setWordWrap(True) 
            heading.setAlignment(Qt.AlignCenter)
            self.category_labels[category_name] = heading
            self.scroll_layout.addWidget(heading)

            grid_widget = QWidget()
            grid_layout = QGridLayout(grid_widget)
            grid_layout.setContentsMargins(0, 0, 0, 0)
            grid_layout.setSpacing(2)

            for index, func in enumerate(funcs):
                btn = AsymmetricalButton(func, color_start="#330062", color_end="#000862", text_color="white")
                btn.setObjectName("advancedBtn")
                
                if func in tooltips:
                    btn.setToolTip(tooltips[func])
                
                btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
                btn.setMinimumHeight(30)
                btn.setMinimumWidth(1) 
                btn.clicked.connect(self.on_button_click)
                row, col = divmod(index, self.advanced_columns)
                grid_layout.addWidget(btn, row, col)
            self.scroll_layout.addWidget(grid_widget)
            
        self.scroll_layout.addStretch()
        self.category_dropdown.blockSignals(False)

    def scroll_to_category(self, category_name):
        if category_name in self.category_labels:
            target_widget = self.category_labels[category_name]
            target_y = max(0, target_widget.pos().y() - 5)
            self.scroll_area.verticalScrollBar().valueChanged.disconnect(self.on_scroll_update_dropdown)
            self.scroll_area.verticalScrollBar().setValue(target_y)
            self.scroll_area.verticalScrollBar().valueChanged.connect(self.on_scroll_update_dropdown)

    def on_scroll_update_dropdown(self, current_scroll_y):
        active_category = None
        for category_name, header_widget in self.category_labels.items():
            if header_widget.pos().y() <= current_scroll_y + 10:
                active_category = category_name
            else:
                break 
                
        if active_category and self.category_dropdown.currentText() != active_category:
            self.category_dropdown.blockSignals(True)
            self.category_dropdown.setCurrentText(active_category)
            self.category_dropdown.blockSignals(False)

    def on_deg_rad_toggle(self, checked):
        self.engine.is_degrees = not checked
        text = "Rad" if checked else "Deg"
        
        self.deg_rad_narrow.blockSignals(True)
        self.deg_rad_wide.blockSignals(True)
        
        self.deg_rad_narrow.setChecked(checked)
        self.deg_rad_narrow.setText(text)
        self.deg_rad_wide.setChecked(checked)
        self.deg_rad_wide.setText(text)
        
        self.deg_rad_narrow.blockSignals(False)
        self.deg_rad_wide.blockSignals(False)
        
        self.evaluate_dynamic(self.expression_display.text())

    def set_mode_standard(self):
        self.calc_mode = "standard"
        self.setMinimumWidth(250)
        self.close_settings()
        self.open_calculator()
        self.resizeEvent(None)

    def set_mode_scientific(self):
        self.calc_mode = "scientific"
        self.setMinimumWidth(300)
        self.close_settings()
        self.open_calculator()
        self.resizeEvent(None)

    def set_mode_converter(self):
        self.close_settings()
        self.open_converter()

    # --- UPDATED: Allows synthetic clicks from the popups to bypass sender() ---
    def on_button_click(self, checked=False, custom_text=None):
        if isinstance(custom_text, str):
            btn_text = custom_text
        elif isinstance(checked, str): 
            btn_text = checked
        else:
            button = self.sender()
            if not button:
                return
            btn_text = button.text()
        self.expression_display.setFocus()

        needs_paren = [
            'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'sec', 'csc', 'cot', 'asec', 'acsc', 'acot', 
            'log', 'ln', 'log2', 'exp', '√', '∛', 'nrt', 'root', 'P', 'C', 'mod', 'apx', 'sgn', 
            'ceil', 'floor', 'disc', 'avg', 'med', 'mode', 'count', 'min', 'max', 'sum', 'prdct', 
            'APn', 'APs', 'GPn', 'GPs', 'random', 'gcd', 'lcm', 'sigmoid', 'relu', 
            'sinh', 'cosh', 'tanh', 'asinh', 'acosh', 'atanh', 'gamma', 'erf'
        ]

        # --- NEW: Intercept clicks if the calculator is in a Result State ---
        if getattr(self, 'is_result_state', False):
            self.set_normal_formatting()
            self.is_result_state = False
            
            if btn_text in ["+", "-", "×", "÷", "^"]:
                # User clicked an operator, so continue the math with the old result!
                prev_result = self.result_display.text()
                if prev_result and not prev_result.startswith("Error"):
                    self.expression_display.clear()
                    self.expression_display.insert(prev_result + btn_text)
                    return
            elif btn_text == "=":
                # User spammed equal, do nothing but keep the result format
                self.evaluate_dynamic(self.expression_display.text(), force=True)
                res = self.result_display.text()
                if not res.startswith("Error"):
                    self.last_evaluated_id = self.db.add_item(self.expression_display.text(), res, starred=False)
                    self.refresh_history_ui()
                self.set_result_formatting()
                self.is_result_state = True
                return
            else:
                # User clicked a number or function, wipe the slate clean
                self.expression_display.clear()
                self.result_display.clear()

        # --- NORMAL OPERATION BELOW ---
        if btn_text == "C":
            self.expression_display.clear()
            self.result_display.clear()
        elif btn_text == "⌫":
            self.expression_display.backspace()
        elif btn_text == "1/x":
            self.expression_display.insert("^(-1)")
        elif btn_text == "|x|":
            self.expression_display.insert("|")
        elif btn_text == "=":
            expr_text = self.expression_display.text().strip()
            if not expr_text: return
            
            self.evaluate_dynamic(expr_text, force=True)
            res = self.result_display.text()
            
            if not res.startswith("Error") and res:
                self.last_evaluated_id = self.db.add_item(expr_text, res, starred=False)
                self.refresh_history_ui()
                
            self.set_result_formatting()
            self.is_result_state = True
        elif btn_text in needs_paren:
            self.expression_display.insert(btn_text + "(")
        else:
            self.expression_display.insert(btn_text)

    # --- NEW: Keyboard Routing Methods ---
    def trigger_equal(self):
        """Allows the physical Enter/Return key to calculate the result."""
        expr_text = self.expression_display.text().strip()
        if not expr_text: return
        
        self.evaluate_dynamic(expr_text, force=True)
        res = self.result_display.text()
        
        if not res.startswith("Error") and res:
            self.last_evaluated_id = self.db.add_item(expr_text, res, starred=False)
            self.refresh_history_ui()
            
        self.set_result_formatting()
        self.is_result_state = True

    def trigger_clear(self):
        """Allows the physical Esc key to clear the calculator."""
        self.expression_display.clear()
        self.result_display.clear()

    # --- NEW: Scientific Notation Formatter ---
    def format_large_number(self, res_str):
        """Converts massive numbers into clean scientific notation to prevent UI squashing."""
        if res_str.startswith("Error"): return res_str
        try:
            # If the number is longer than 15 chars and isn't already formatted
            if len(res_str) > 15 and 'e' not in res_str.lower():
                return f"{float(res_str):.8e}"
        except ValueError:
            pass
        return res_str

    def evaluate_dynamic(self, text, force=False):
        # Wake up formatting if user manually types via keyboard
        if getattr(self, 'is_result_state', False) and not force:
            self.set_normal_formatting()
            self.is_result_state = False
            
        if not text.strip():
            self.result_display.clear()
            return
            
        result = self.engine.calculate(text)
        
        # --- UPDATED: Pass the result through the formatter before displaying ---
        res_str = self.format_large_number(str(result)) 
        
        if not res_str.startswith("Error:"):
            self.result_display.setText(res_str)
        elif force:
            self.result_display.setText(res_str)

    def set_normal_formatting(self):
        self.expression_display.size_ratio = 0.55
        self.result_display.size_ratio = 0.45
        self.expression_display.setObjectName("displayTop")
        self.result_display.setObjectName("displayBottom")
        self.expression_display.style().unpolish(self.expression_display)
        self.expression_display.style().polish(self.expression_display)
        self.result_display.style().unpolish(self.result_display)
        self.result_display.style().polish(self.result_display)
        self.expression_display.update_font_size()
        self.result_display.update_font_size()

    def set_result_formatting(self):
        self.expression_display.size_ratio = 0.45
        self.result_display.size_ratio = 0.55
        self.expression_display.setObjectName("displayBottom")
        self.result_display.setObjectName("displayTop")
        self.expression_display.style().unpolish(self.expression_display)
        self.expression_display.style().polish(self.expression_display)
        self.result_display.style().unpolish(self.result_display)
        self.result_display.style().polish(self.result_display)
        self.expression_display.update_font_size()
        self.result_display.update_font_size()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = CalculatorApp()
    window.show()
    sys.exit(app.exec())