import json
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, 
                               QPushButton, QLabel, QComboBox, QStackedWidget, QSizePolicy, QScrollArea, QTabBar, QApplication)
from PySide6.QtCore import Qt, QThread, QObject, Signal, QLocale, QSettings
from PySide6.QtGui import QDoubleValidator

class _CurrencyPrefetchWorker(QObject):
    """
    Runs the (blocking) Frankfurter API calls on a background thread so the
    app never freezes while fetching currency names/rates. Kicked off ONLY
    when the Currency tab is opened.
    """
    finished = Signal()

    def __init__(self, engine):
        super().__init__()
        self.engine = engine

    def run(self):
        self.engine.prefetch_currency_data()
        self.finished.emit()

class ResponsiveGrid(QWidget):
    def __init__(self, widgets):
        super().__init__()
        self.widgets = widgets
        self.grid = QGridLayout(self)
        self.grid.setSpacing(15) 
        self.grid.setContentsMargins(10, 10, 10, 10)
        self._current_cols = 0
        self._rebuild_grid(2)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cols = max(2, self.width() // 140)
        if cols != self._current_cols:
            self._rebuild_grid(cols)

    def _rebuild_grid(self, cols):
        self._current_cols = cols
        for widget in self.widgets:
            self.grid.removeWidget(widget)
        for index, widget in enumerate(self.widgets):
            row, col = divmod(index, cols)
            self.grid.addWidget(widget, row, col)

class ConverterUI(QWidget):
    def __init__(self, engine, btn_class, display_class):
        super().__init__()
        self.engine = engine
        self.BtnClass = btn_class
        self.DisplayClass = display_class
        self.categories_list = self.engine.get_categories()
        
        self.current_tab_idx = 0
        self.active_driver = "from" 
        self.current_input = ""
        self.currency_ready = False
        
        # --- NEW: Persistent Settings for Converter ---
        self.settings = QSettings("MouktikPanda", "ScientificCalculator")
        try:
            self.tab_states = json.loads(self.settings.value("converter_tab_states", "{}"))
        except:
            self.tab_states = {}
            
        self.init_ui()
        # NOTE: Pre-fetch is intentionally removed from startup here!

    def _start_currency_prefetch(self):
        """Warms the Frankfurter currency cache in the background."""
        self._currency_thread = QThread(self)
        self._currency_worker = _CurrencyPrefetchWorker(self.engine)
        self._currency_worker.moveToThread(self._currency_thread)
        self._currency_thread.started.connect(self._currency_worker.run)
        self._currency_worker.finished.connect(self._on_currency_ready)
        self._currency_thread.start()

    def _on_currency_ready(self):
        self.currency_ready = True
        self._currency_thread.quit()
        self._currency_thread.wait()
        
        # Automatically refresh dropdowns if user is currently staring at the Currency tab
        if self.categories_list[self.current_tab_idx] == "Currency":
            self.load_category_data("Currency")
        self.update_live_indicator()

    def closeEvent(self, event):
        thread = getattr(self, "_currency_thread", None)
        if thread is not None and thread.isRunning():
            thread.quit()
            thread.wait(1000)
        super().closeEvent(event)

    def init_ui(self):
        self.stack = QStackedWidget(self)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(self.stack)

        # ---------------------------------------------------------
        # PAGE 1: HOME GRID
        # ---------------------------------------------------------
        self.home_page = QWidget()
        home_layout = QVBoxLayout(self.home_page)
        home_layout.setContentsMargins(0, 0, 0, 0)
        
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        
        grid_container = QWidget()
        grid_container_layout = QVBoxLayout(grid_container)
        
        title = QLabel("Unit Converter")
        title.setObjectName("titleLabel")
        grid_container_layout.addWidget(title, alignment=Qt.AlignCenter)
        
        categories_icons = {
            "Length": "📏", "Mass": "⚖️", "Volume": "🧊", "Area": "🗺️",
            "Speed": "🚀", "Time": "⏱️", "Pressure": "🗜️", "Energy / Work": "⚡",
            "Power": "🔋", "Force": "🏗️", "Angle": "📐", "Digital Storage": "💾",
            "Data Transfer Rate": "📶", "Frequency": "〰️", "Temperature": "🌡️", 
            "Numeral Systems": "🔢", "Fuel Economy": "⛽", "Currency": "💱"
        }
        
        cards = []
        for cat in self.categories_list:
            icon = categories_icons.get(cat, "🔄")
            if cat == "Data Transfer Rate":
                btn = self.BtnClass(f"{icon}\nData\nTransfer", color_start="#000", color_end="#000")
            elif cat == "Numeral Systems":
                btn = self.BtnClass(f"{icon}\nNumeral\nSystems", color_start="#000", color_end="#000")
            else:
                btn = self.BtnClass(f"{icon}\n{cat}", color_start="#000", color_end="#000")
            
            btn.setObjectName("operatorBtn") 
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setFixedHeight(85) 
            btn.setMinimumWidth(55)
            btn.clicked.connect(lambda checked=False, c=cat: self.open_category(c))
            cards.append(btn)
            
        self.grid_widget = ResponsiveGrid(cards)
        grid_container_layout.addWidget(self.grid_widget)
        grid_container_layout.addStretch()
        
        scroll_area.setWidget(grid_container)
        home_layout.addWidget(scroll_area)
        self.stack.addWidget(self.home_page)

        # ---------------------------------------------------------
        # PAGE 2: ACTIVE CONVERSION SCREEN 
        # ---------------------------------------------------------
        self.active_page = QWidget()
        active_layout = QVBoxLayout(self.active_page)
        active_layout.setContentsMargins(10, 5, 10, 5) 
        
        # 1. Header (Back Button + Title)
        header_layout = QHBoxLayout()
        btn_back = QPushButton("←")
        btn_back.setObjectName("topBarBtn")
        btn_back.setCursor(Qt.PointingHandCursor)
        btn_back.clicked.connect(lambda: self.stack.setCurrentWidget(self.home_page))
        
        self.title_lbl = QLabel("Unit converter")
        self.title_lbl.setObjectName("titleLabel")
        
        header_layout.addWidget(btn_back)
        header_layout.addWidget(self.title_lbl)
        header_layout.addStretch()
        active_layout.addLayout(header_layout)

        # 2. Samsung Style Scrollable Tabs
        self.category_tabs = QTabBar()
        self.category_tabs.setUsesScrollButtons(True) 
        self.category_tabs.setDrawBase(False)
        
        for cat in self.categories_list:
            self.category_tabs.addTab(cat)
            
        self.category_tabs.currentChanged.connect(self.on_tab_changed)
        active_layout.addWidget(self.category_tabs)
        active_layout.addSpacing(5)
        
        
        validator = QDoubleValidator()
        validator.setLocale(QLocale(QLocale.C)) 

        # 3. Card 1 (Top / "From")
        self.card_from = QWidget()
        self.card_from.setAttribute(Qt.WA_StyledBackground, True) 
        self.card_from.setObjectName("cardPanel")
        card_from_layout = QVBoxLayout(self.card_from)
        card_from_layout.setContentsMargins(15, 5, 15, 5) 
        card_from_layout.setSpacing(0)
        
        combo_row_from = QHBoxLayout()
        combo_row_from.setSpacing(4) 
        
        self.combo_from = QComboBox()
        self.combo_from.setObjectName("navDropdown")
        self.combo_from.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.combo_from.setCursor(Qt.PointingHandCursor)
        self.combo_from.view().setMinimumWidth(240) 
        self.combo_from.currentIndexChanged.connect(self.on_unit_changed)
        
        lbl_arrow_from = QLabel("〉")
        lbl_arrow_from.setObjectName("mutedLabel")
        lbl_arrow_from.setCursor(Qt.PointingHandCursor)
        lbl_arrow_from.mousePressEvent = lambda e: self.combo_from.showPopup() 

        combo_row_from.addWidget(self.combo_from)
        combo_row_from.addWidget(lbl_arrow_from)
        combo_row_from.addStretch()

        self.display_from = self.DisplayClass("", size_ratio=0.65)
        self.display_from.setValidator(validator)
        self.display_from.setObjectName("displayTop") 
        self.display_from.setAlignment(Qt.AlignRight)
        self.display_from.setReadOnly(False) 
        self.display_from.setPlaceholderText("0")
        self.display_from.setMinimumHeight(40) 
        self.display_from.textEdited.connect(self.on_from_edited)

        card_from_layout.addLayout(combo_row_from)
        card_from_layout.addWidget(self.display_from)
        active_layout.addWidget(self.card_from)
        
        # 4. Card 2 (Bottom / "To")
        self.card_to = QWidget()
        self.card_to.setAttribute(Qt.WA_StyledBackground, True) 
        self.card_to.setObjectName("cardPanel")
        card_to_layout = QVBoxLayout(self.card_to)
        card_to_layout.setContentsMargins(15, 5, 15, 5) 
        card_to_layout.setSpacing(0)
        
        combo_row_to = QHBoxLayout()
        combo_row_to.setSpacing(4) 
        
        self.combo_to = QComboBox()
        self.combo_to.setObjectName("navDropdown")
        self.combo_to.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.combo_to.setCursor(Qt.PointingHandCursor)
        self.combo_to.view().setMinimumWidth(240) 
        self.combo_to.currentIndexChanged.connect(self.on_unit_changed)
        
        lbl_arrow_to = QLabel("〉")
        lbl_arrow_to.setObjectName("mutedLabel")
        lbl_arrow_to.setCursor(Qt.PointingHandCursor)
        lbl_arrow_to.mousePressEvent = lambda e: self.combo_to.showPopup() 

        combo_row_to.addWidget(self.combo_to)
        combo_row_to.addWidget(lbl_arrow_to)
        combo_row_to.addStretch()

        self.display_to = self.DisplayClass("", size_ratio=0.65)
        self.display_to.setValidator(validator)
        self.display_to.setObjectName("displayTop") 
        self.display_to.setAlignment(Qt.AlignRight)
        self.display_to.setReadOnly(False) 
        self.display_to.setPlaceholderText("0")
        self.display_to.setMinimumHeight(40) 
        self.display_to.textEdited.connect(self.on_to_edited)

        card_to_layout.addLayout(combo_row_to)
        card_to_layout.addWidget(self.display_to)
        active_layout.addWidget(self.card_to)
        
        active_layout.addSpacing(10)

        # 5. Converter Numpad
        numpad_layout = QGridLayout()
        numpad_layout.setSpacing(2)
        numpad_layout.setContentsMargins(0,0,0,0)
        
        buttons = [
            ['7', '8', '9', '⌫'],
            ['4', '5', '6', 'C'],
            ['1', '2', '3', '⇅'],
            ['00', '0', '.', '+/-']
        ]
        
        for row, items in enumerate(buttons):
            for col, text in enumerate(items):
                if not text: continue
                
                role = "numberBtn"
                if text in ['⌫', 'C', '⇅']: role = "clearBtn"
                elif text == '+/-': role = "operatorBtn"
                
                btn = self.BtnClass(text)
                btn.setObjectName(role)
                btn.setFocusPolicy(Qt.FocusPolicy.NoFocus) 
                btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
                btn.setMinimumHeight(25) 
                btn.clicked.connect(self.on_numpad_click)
                numpad_layout.addWidget(btn, row, col)

        active_layout.addLayout(numpad_layout)
        self.stack.addWidget(self.active_page)
        
        # Initialize the very first tab
        self.load_category_data(self.categories_list[0])

    def update_combo_widths(self):
        text_from = self.combo_from.currentText()
        if text_from:
            fm = self.combo_from.fontMetrics()
            self.combo_from.setFixedWidth(fm.horizontalAdvance(text_from) + 4)
            
        text_to = self.combo_to.currentText()
        if text_to:
            fm = self.combo_to.fontMetrics()
            self.combo_to.setFixedWidth(fm.horizontalAdvance(text_to) + 4)

    def update_live_indicator(self):
        cat = self.categories_list[self.category_tabs.currentIndex()]
        if cat == "Currency":
            status = getattr(self.engine, 'api_status', 'Offline')
            if status == "Live":
                self.title_lbl.setText("Currency Converter  🟢 Live")
            elif status == "Fetching...":
                self.title_lbl.setText("Currency Converter  🟡 Fetching...")
            else:
                self.title_lbl.setText("Currency Converter  🔴 Offline")
        else:
            self.title_lbl.setText("Unit converter")

    def save_current_state(self):
        """Called by the main app when closing to ensure the final active tab is saved."""
        cat = self.categories_list[self.category_tabs.currentIndex()]
        self.tab_states[cat] = {
            "unit_from": self.combo_from.currentText(),
            "unit_to": self.combo_to.currentText(),
            "txt_from": self.display_from.text(),
            "txt_to": self.display_to.text(),
            "driver": self.active_driver
        }
        self.settings.setValue("converter_tab_states", json.dumps(self.tab_states))

    def open_category(self, category_name):
        idx = self.categories_list.index(category_name)
        if self.category_tabs.currentIndex() != idx:
            self.category_tabs.setCurrentIndex(idx)
        self.stack.setCurrentWidget(self.active_page)
        self.display_from.setFocus() 

    def on_tab_changed(self, new_index):
        old_cat = self.categories_list[self.current_tab_idx]
        self.tab_states[old_cat] = {
            "unit_from": self.combo_from.currentText(),
            "unit_to": self.combo_to.currentText(),
            "txt_from": self.display_from.text(),
            "txt_to": self.display_to.text(),
            "driver": self.active_driver
        }
        self.settings.setValue("converter_tab_states", json.dumps(self.tab_states))
        
        self.current_tab_idx = new_index
        new_cat = self.categories_list[new_index]
        self.load_category_data(new_cat)
        self.update_live_indicator()

    def load_category_data(self, category_name):
        # --- NEW: Lazy load currency data only when opened! ---
        if category_name == "Currency" and not self.currency_ready:
            if not hasattr(self, '_currency_thread') or not self._currency_thread.isRunning():
                self.engine.api_status = "Fetching..." 
                self.update_live_indicator()
                self._start_currency_prefetch()

        units = self.engine.get_units(category_name)
        
        self.combo_from.blockSignals(True)
        self.combo_to.blockSignals(True)
        self.display_from.blockSignals(True)
        self.display_to.blockSignals(True)
        
        self.combo_from.clear()
        self.combo_to.clear()
        self.combo_from.addItems(units)
        self.combo_to.addItems(units)
        
        saved_state = self.tab_states.get(category_name)
        
        if saved_state:
            # Safely restore by text name so dynamic lists (Currency) don't break
            if "unit_from" in saved_state:
                self.combo_from.setCurrentText(saved_state["unit_from"])
                self.combo_to.setCurrentText(saved_state["unit_to"])
            else:
                self.combo_from.setCurrentIndex(saved_state.get("idx_from", 0))
                self.combo_to.setCurrentIndex(saved_state.get("idx_to", 1))
                
            self.display_from.setText(saved_state.get("txt_from", "0"))
            self.display_to.setText(saved_state.get("txt_to", "0"))
            self.active_driver = saved_state.get("driver", "from")
        else:
            if len(units) > 1:
                self.combo_to.setCurrentIndex(1)
            self.display_from.setText("0")
            self.display_to.setText("0")
            self.active_driver = "from"
            
        self.update_combo_widths() 
            
        self.combo_from.blockSignals(False)
        self.combo_to.blockSignals(False)
        self.display_from.blockSignals(False)
        self.display_to.blockSignals(False)
        
        # Trigger a passive conversion so the numbers match the newly loaded units perfectly
        self.on_unit_changed()

    def on_numpad_click(self):
        btn = self.sender()
        val = btn.text()
        
        focused = QApplication.focusWidget()
        if focused == self.display_to:
            self.active_driver = "to"
            active_disp = self.display_to
        elif focused == self.display_from:
            self.active_driver = "from"
            active_disp = self.display_from
        else:
            active_disp = self.display_to if self.active_driver == "to" else self.display_from
        
        if val == "C":
            self.display_from.clear()
            self.display_to.clear()
            return
        elif val == "⌫":
            active_disp.backspace()
        elif val == "⇅":
            idx_from = self.combo_from.currentIndex()
            idx_to = self.combo_to.currentIndex()
            self.combo_from.blockSignals(True)
            self.combo_to.blockSignals(True)
            self.combo_from.setCurrentIndex(idx_to)
            self.combo_to.setCurrentIndex(idx_from)
            self.combo_from.blockSignals(False)
            self.combo_to.blockSignals(False)
            self.on_unit_changed() 
            return
        elif val == "+/-":
            current_text = active_disp.text()
            if current_text.startswith("-"):
                active_disp.setText(current_text[1:])
            else:
                active_disp.setText("-" + current_text)
        elif val == ".":
            if "." not in active_disp.text():
                active_disp.insert(".")
        else:
            active_disp.insert(val)
            
        if self.active_driver == "to":
            self.on_to_edited(active_disp.text())
        else:
            self.on_from_edited(active_disp.text())

    def on_unit_changed(self):
        self.update_combo_widths() 
        if self.active_driver == "to":
            self.trigger_conversion_to()
        else:
            self.trigger_conversion_from()

    def on_from_edited(self, text):
        self.active_driver = "from"
        self.trigger_conversion_from()

    def on_to_edited(self, text):
        self.active_driver = "to"
        self.trigger_conversion_to()

    def trigger_conversion_from(self):
        cat = self.categories_list[self.category_tabs.currentIndex()]
        u_from = self.combo_from.currentText()
        u_to = self.combo_to.currentText()
        val_str = self.display_from.text()
        
        val = val_str if val_str not in ["", "-", ".", "-."] else "0"
        res = self.engine.convert(cat, val, u_from, u_to)
        
        self.display_to.blockSignals(True)
        self.display_to.setText(str(res))
        self.display_to.blockSignals(False)

    def trigger_conversion_to(self):
        cat = self.categories_list[self.category_tabs.currentIndex()]
        u_from = self.combo_to.currentText() 
        u_to = self.combo_from.currentText()
        val_str = self.display_to.text()
        
        val = val_str if val_str not in ["", "-", ".", "-."] else "0"
        res = self.engine.convert(cat, val, u_from, u_to)
        
        self.display_from.blockSignals(True)
        self.display_from.setText(str(res))
        self.display_from.blockSignals(False)