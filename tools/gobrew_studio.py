#!/usr/bin/env python3
"""
GOBREW :: tools/gobrew_studio.py
GoBrew Studio — редактор движка в духе Godot/Roblox Studio:
докируемые панели, живой вьюпорт PSP, дерево проекта, консоль EVAL,
менеджер сцен, редактор Lua, конвертер ассетов. PySide6 (Qt6).

Запуск: gobrew ui / gobrew studio   (или двойной клик по exe)
Смоук:  gobrew studio --smoke
"""
from __future__ import annotations

import io
import json
import pathlib
import queue
import sys
import threading

from PySide6 import QtCore, QtGui, QtWidgets

from gobrew_common import app_root
from gobrew_bridge import BridgeError, GobrewBridge

APP = app_root()
VERSION = "0.3.0"

APP_NAME = "GoBrew Studio"

# Godot-подобная тёмная палитра
QSS = """
QMainWindow, QDialog { background: #1d2229; }
QWidget { background: #1d2229; color: #dfe3ea; font-size: 13px; }
QMenuBar { background: #161a20; }
QMenuBar::item:selected { background: #2b4a3e; }
QMenu { background: #232830; border: 1px solid #2e3440; }
QMenu::item:selected { background: #2b4a3e; }
QToolBar { background: #1a1e25; border-bottom: 1px solid #2e3440; spacing: 4px; }
QToolButton { background: transparent; border: 1px solid transparent; padding: 5px 9px; }
QToolButton:hover { background: #2b4a3e; border-radius: 4px; }
QDockWidget { color: #9fb8ab; font-weight: 600; }
QDockWidget::title { background: #23282f; padding: 6px; border-bottom: 2px solid #2e3440; }
QTabWidget::pane { border: 1px solid #2e3440; }
QTabBar::tab { background: #232830; color: #8a8f9c; padding: 7px 18px; }
QTabBar::tab:selected { background: #1d2229; color: #4fd6a0; border-bottom: 2px solid #4fd6a0; }
QPlainTextEdit, QTextEdit, QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
  background: #14171d; border: 1px solid #2e3440; border-radius: 4px;
  selection-background-color: #2b4a3e; }
QLineEdit:focus, QPlainTextEdit:focus { border-color: #4fd6a0; }
QPushButton { background: #2a303a; border: 1px solid #353d4a; border-radius: 4px;
  padding: 6px 14px; color: #dfe3ea; }
QPushButton:hover { background: #31435c; border-color: #4fd6a0; }
QPushButton:disabled { color: #5a5f6a; }
QPushButton#accent { background: #2b6b52; border-color: #4fd6a0; font-weight: 600; }
QPushButton#gold  { background: #7a5a17; border-color: #ffaa3c; font-weight: 600; }
QListWidget, QTreeWidget { background: #14171d; border: 1px solid #2e3440; }
QListWidget::item, QTreeWidget::item { padding: 3px; }
QListWidget::item:selected, QTreeWidget::item:selected { background: #2b4a3e; color: #dfe3ea; }
QHeaderView::section { background: #232830; border: none; padding: 4px; }
QStatusBar { background: #161a20; color: #8a8f9c; }
QLabel#viewport { background: #0b0d10; border: 1px solid #2e3440; }
QLabel#viewportLabel { color: #3a4048; font-size: 15px; }
QCheckBox::indicator { width: 15px; height: 15px; }
QSplitter::handle { background: #2e3440; }
"""

ACCENT = "#4fd6a0"
GOLD = "#ffaa3c"
DANGER = "#ff5c5c"
GRAY = "#8a8f9c"


def dark_palette() -> QtGui.QPalette:
    p = QtGui.QPalette()
    p.setColor(QtGui.QPalette.ColorRole.Window, QtGui.QColor("#1d2229"))
    p.setColor(QtGui.QPalette.ColorRole.WindowText, QtGui.QColor("#dfe3ea"))
    p.setColor(QtGui.QPalette.ColorRole.Base, QtGui.QColor("#14171d"))
    p.setColor(QtGui.QPalette.ColorRole.AlternateBase, QtGui.QColor("#1a1e25"))
    p.setColor(QtGui.QPalette.ColorRole.Text, QtGui.QColor("#dfe3ea"))
    p.setColor(QtGui.QPalette.ColorRole.Button, QtGui.QColor("#2a303a"))
    p.setColor(QtGui.QPalette.ColorRole.ButtonText, QtGui.QColor("#dfe3ea"))
    p.setColor(QtGui.QPalette.ColorRole.Highlight, QtGui.QColor("#2b4a3e"))
    p.setColor(QtGui.QPalette.ColorRole.HighlightedText, QtGui.QColor("#eafff6"))
    p.setColor(QtGui.QPalette.ColorRole.ToolTipBase, QtGui.QColor("#232830"))
    p.setColor(QtGui.QPalette.ColorRole.ToolTipText, QtGui.QColor("#dfe3ea"))
    p.setColor(QtGui.QPalette.ColorRole.PlaceholderText, QtGui.QColor("#5a5f6a"))
    p.setColor(QtGui.QPalette.ColorGroup.Disabled, QtGui.QPalette.ColorRole.Text,
               QtGui.QColor("#5a5f6a"))
    p.setColor(QtGui.QPalette.ColorGroup.Disabled, QtGui.QPalette.ColorRole.ButtonText,
               QtGui.QColor("#5a5f6a"))
    return p


class Studio(QtWidgets.QMainWindow):
    def __init__(self, smoke: bool = False) -> None:
        super().__init__()
        self.smoke = smoke
        self.q: queue.Queue = queue.Queue()
        self.busy = False
        self._shot_pixmap: QtGui.QPixmap | None = None
        self._editor_path: pathlib.Path | None = None
        self._asset_pix: QtGui.QPixmap | None = None

        self.setWindowTitle(f"{APP_NAME} — GoBrew {VERSION}")
        self.resize(1280, 800)
        self.setWindowIcon(QtGui.QIcon(str(APP / "packaging" / "icon.png"))
                           if (APP / "packaging" / "icon.png").exists()
                           else self.style().standardIcon(QtWidgets.QStyle.StandardPixmap.SP_ComputerIcon))

        self._actions()
        self._toolbar()
        self._central()
        self._docks()
        self._statusbar()
        self._load_config()

        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._pump)
        self._timer.start(110)

        self.refresh_tree()
        self.refresh_scenes()
        self.refresh_assets()

        self.shot_timer = QtCore.QTimer(self)
        self.shot_timer.timeout.connect(self._auto_shot)
        self.shot_timer.start(1500)

        self.log_timer = QtCore.QTimer(self)
        self.log_timer.timeout.connect(self._auto_log)
        self.log_timer.start(2200)

        if smoke:
            QtCore.QTimer.singleShot(2500, self.close)

    # ------------------------------------------------------------ async
    def worker(self, fn, cb) -> None:
        def run():
            try:
                self.q.put((cb, ("ok", fn())))
            except Exception as e:  # noqa: BLE001
                self.q.put((cb, ("err", e)))
        threading.Thread(target=run, daemon=True).start()

    def _pump(self) -> None:
        try:
            while True:
                cb, (status, payload) = self.q.get_nowait()
                try:
                    cb(status, payload)
                except Exception as e:  # noqa: BLE001
                    self.set_status(f"ui error: {e}", DANGER)
        except queue.Empty:
            pass

    def bridge(self) -> GobrewBridge:
        return GobrewBridge(
            host=self.host_edit.text().strip() or "127.0.0.1",
            port=int(self.port_edit.text() or 7777),
            timeout=float(self.timeout_edit.text() or 8),
        )

    def set_status(self, text: str, color: str = GRAY) -> None:
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"color: {color};")

    def _load_config(self) -> None:
        try:
            cfg = json.loads((APP / "gobrew.json").read_text(encoding="utf-8"))
            psp = cfg.get("psp", {})
            self.host_edit.setText(psp.get("host", "192.168.1.77"))
            self.port_edit.setText(str(psp.get("port", 7777)))
            self.timeout_edit.setText(str(psp.get("timeout", 8)))
        except Exception:  # noqa: BLE001
            pass

    def save_config(self) -> None:
        try:
            cfg = json.loads((APP / "gobrew.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            cfg = {"psp": {}, "project": {"name": "gobrew", "psp_dir": "psp", "docs_dir": "docs"}}
        cfg.setdefault("psp", {})
        cfg["psp"]["host"] = self.host_edit.text().strip()
        cfg["psp"]["port"] = int(self.port_edit.text() or 7777)
        cfg["psp"]["timeout"] = int(self.timeout_edit.text() or 8)
        (APP / "gobrew.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False), "utf-8")
        self.set_status("config saved", ACCENT)

    # ------------------------------------------------------------ menus
    def _actions(self) -> None:
        self.act_ping = QtGui.QAction("Ping", self)
        self.act_ping.triggered.connect(self.on_ping)
        self.act_deploy = QtGui.QAction("Deploy psp/", self)
        self.act_deploy.triggered.connect(self.on_deploy)
        self.act_reload = QtGui.QAction("Reload game", self)
        self.act_reload.triggered.connect(self.on_reload)
        self.act_shot = QtGui.QAction("Screenshot", self)
        self.act_shot.triggered.connect(self.on_shot_manual)
        self.act_save_cfg = QtGui.QAction("Save config", self)
        self.act_save_cfg.triggered.connect(self.save_config)
        self.act_exit = QtGui.QAction("Exit", self)
        self.act_exit.triggered.connect(self.close)
        self.act_about = QtGui.QAction("About", self)
        self.act_about.triggered.connect(self._about)

    def _about(self) -> None:
        QtWidgets.QMessageBox.information(
            self, APP_NAME,
            f"GoBrew Studio {VERSION}\n\n"
            "Lua-движок для PSP Go (OneLua v4) с живым мостом по WiFi.\n"
            "Вьюпорт показывает реальный экран консоли,\n"
            "Console выполняет Lua в работающей игре,\n"
            "Scenes/Editor/Assets работают с проектом и устройством.")

    def _toolbar(self) -> None:
        tb = self.addToolBar("main")
        tb.setMovable(False)
        tb.addAction(self.act_ping)
        tb.addAction(self.act_deploy)
        tb.addAction(self.act_reload)
        tb.addAction(self.act_shot)
        tb.addSeparator()
        self.host_edit = QtWidgets.QLineEdit("192.168.1.77")
        self.host_edit.setFixedWidth(130)
        self.port_edit = QtWidgets.QLineEdit("7777")
        self.port_edit.setFixedWidth(60)
        self.timeout_edit = QtWidgets.QLineEdit("8")
        self.timeout_edit.setFixedWidth(44)
        tb.addWidget(QtWidgets.QLabel(" host "))
        tb.addWidget(self.host_edit)
        tb.addWidget(QtWidgets.QLabel(" port "))
        tb.addWidget(self.port_edit)
        tb.addWidget(QtWidgets.QLabel(" timeout "))
        tb.addWidget(self.timeout_edit)
        btn = QtWidgets.QPushButton("Save config")
        btn.clicked.connect(self.save_config)
        tb.addWidget(btn)

        menu = self.menuBar()
        m_file = menu.addMenu("&File")
        m_file.addAction(self.act_save_cfg)
        m_file.addAction(self.act_exit)
        m_psp = menu.addMenu("&PSP")
        m_psp.addAction(self.act_ping)
        m_psp.addAction(self.act_shot)
        m_psp.addAction(self.act_deploy)
        m_psp.addAction(self.act_reload)
        m_help = menu.addMenu("&Help")
        m_help.addAction(self.act_about)

    # ---------------------------------------------------------- central
    def _central(self) -> None:
        tabs = QtWidgets.QTabWidget()
        self.setCentralWidget(tabs)
        tabs.addTab(self._viewport_tab(), "Viewport")
        tabs.addTab(self._editor_tab(), "Code Editor")

    def _viewport_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)
        bar = QtWidgets.QHBoxLayout()
        self.shot_auto = QtWidgets.QCheckBox("Live 1.5s")
        self.shot_auto.setChecked(True)
        bar.addWidget(self.shot_auto)
        b = QtWidgets.QPushButton("Grab")
        b.setObjectName("accent")
        b.clicked.connect(self.on_shot_manual)
        bar.addWidget(b)
        b2 = QtWidgets.QPushButton("Save as...")
        b2.clicked.connect(self.on_shot_save)
        bar.addWidget(b2)
        bar.addStretch(1)
        self.shot_info = QtWidgets.QLabel("480x272 — реальный экран PSP Go")
        self.shot_info.setStyleSheet(f"color: {GRAY};")
        bar.addWidget(self.shot_info)
        lay.addLayout(bar)

        self.viewport = QtWidgets.QLabel("no signal\n\nподключись (Ping) — картинка появится сама")
        self.viewport.setObjectName("viewport")
        self.viewport.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.viewport.setMinimumSize(640, 360)
        lay.addWidget(self.viewport, 1)
        return w

    def _editor_tab(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)
        bar = QtWidgets.QHBoxLayout()
        self.editor_combo = QtWidgets.QComboBox()
        self.editor_combo.setMinimumWidth(340)
        self.editor_combo.currentIndexChanged.connect(lambda _: self.editor_load())
        bar.addWidget(self.editor_combo)
        be = QtWidgets.QPushButton("Load")
        be.clicked.connect(self.editor_load)
        bar.addWidget(be)
        bs = QtWidgets.QPushButton("Save")
        bs.clicked.connect(lambda: self.editor_save(push=False, reload_after=False))
        bar.addWidget(bs)
        bp = QtWidgets.QPushButton("Save + Push")
        bp.setObjectName("accent")
        bp.clicked.connect(lambda: self.editor_save(push=True, reload_after=False))
        bar.addWidget(bp)
        bpr = QtWidgets.QPushButton("Save + Push + Reload")
        bpr.setObjectName("gold")
        bpr.clicked.connect(lambda: self.editor_save(push=True, reload_after=True))
        bar.addWidget(bpr)
        bar.addStretch(1)
        lay.addLayout(bar)

        self.editor = QtWidgets.QPlainTextEdit()
        f = QtGui.QFont("Consolas")
        f.setStyleHint(QtGui.QFont.StyleHint.Monospace)
        f.setPointSize(10)
        self.editor.setFont(f)
        self.editor.setTabStopDistance(28)
        self.editor.setLineWrapMode(QtWidgets.QPlainTextEdit.LineWrapMode.NoWrap)
        lay.addWidget(self.editor, 1)
        return w

    # ------------------------------------------------------------- docks
    def _docks(self) -> None:
        # --- Project (слева)
        self.dock_project = QtWidgets.QDockWidget("Project", self)
        tree = QtWidgets.QTreeWidget()
        tree.setHeaderHidden(True)
        tree.itemDoubleClicked.connect(self._tree_open)
        self.tree = tree
        self.dock_project.setWidget(tree)
        self.addDockWidget(QtCore.Qt.DockWidgetArea.LeftDockWidgetArea, self.dock_project)

        # --- Scenes (справа)
        self.dock_scenes = QtWidgets.QDockWidget("Scenes", self)
        sw = QtWidgets.QWidget()
        sv = QtWidgets.QVBoxLayout(sw)
        sv.setContentsMargins(4, 4, 4, 4)
        self.scenes_list = QtWidgets.QListWidget()
        self.scenes_list.itemDoubleClicked.connect(lambda _: self.scene_switch())
        sv.addWidget(self.scenes_list)
        for text, cmd, obj in (
            ("New scene...", self.scene_new, None),
            ("Open in editor", self.scene_open, None),
            ("Push to PSP", self.scene_push, None),
            ("Push + Reload", self.scene_push_reload, "gold"),
            ("Switch on device", self.scene_switch, "accent"),
        ):
            btn = QtWidgets.QPushButton(text)
            btn.clicked.connect(cmd)
            if obj:
                btn.setObjectName(obj)
            sv.addWidget(btn)
        hint = QtWidgets.QLabel("двойной клик по сцене — Switch")
        hint.setStyleSheet(f"color: {GRAY};")
        sv.addWidget(hint)
        self.dock_scenes.setWidget(sw)
        self.addDockWidget(QtCore.Qt.DockWidgetArea.RightDockWidgetArea, self.dock_scenes)

        # --- Assets (справа, табом под Scenes)
        self.dock_assets = QtWidgets.QDockWidget("Assets", self)
        aw = QtWidgets.QWidget()
        av = QtWidgets.QVBoxLayout(aw)
        av.setContentsMargins(4, 4, 4, 4)
        self.assets_list = QtWidgets.QListWidget()
        self.assets_list.currentRowChanged.connect(lambda _: self.asset_preview())
        av.addWidget(self.assets_list)
        bc = QtWidgets.QPushButton("Convert PC image...")
        bc.setObjectName("accent")
        bc.clicked.connect(self.asset_convert)
        av.addWidget(bc)
        self.preview = QtWidgets.QLabel("preview")
        self.preview.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumHeight(120)
        self.preview.setStyleSheet("background: #0b0d10; border: 1px solid #2e3440;")
        av.addWidget(self.preview, 1)
        self.dock_assets.setWidget(aw)
        self.addDockWidget(QtCore.Qt.DockWidgetArea.RightDockWidgetArea, self.dock_assets)
        self.tabifyDockWidget(self.dock_scenes, self.dock_assets)
        self.dock_scenes.raise_()

        # --- Console (снизу)
        self.dock_console = QtWidgets.QDockWidget("Console", self)
        cw = QtWidgets.QWidget()
        cv = QtWidgets.QVBoxLayout(cw)
        cv.setContentsMargins(4, 4, 4, 4)
        self.console = QtWidgets.QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setMaximumBlockCount(2000)
        cf = QtGui.QFont("Consolas")
        cf.setStyleHint(QtGui.QFont.StyleHint.Monospace)
        cf.setPointSize(9)
        self.console.setFont(cf)
        cv.addWidget(self.console, 1)
        erow = QtWidgets.QHBoxLayout()
        erow.addWidget(QtWidgets.QLabel("eval>"))
        self.eval_edit = QtWidgets.QLineEdit()
        self.eval_edit.setPlaceholderText("Lua в работающей игре, например: GB.scenes.name()")
        self.eval_edit.returnPressed.connect(self.eval_run)
        erow.addWidget(self.eval_edit, 1)
        br = QtWidgets.QPushButton("Run")
        br.setObjectName("accent")
        br.clicked.connect(self.eval_run)
        erow.addWidget(br)
        cv.addLayout(erow)
        self.dock_console.setWidget(cw)
        self.addDockWidget(QtCore.Qt.DockWidgetArea.BottomDockWidgetArea, self.dock_console)
        self.resizeDocks([self.dock_project, self.dock_scenes], [260, 300],
                         QtCore.Qt.Orientation.Horizontal)
        self.resizeDocks([self.dock_console], [230], QtCore.Qt.Orientation.Vertical)

        # меню View
        m_view = self.menuBar().addMenu("&View")
        for name, dock in (("Project", self.dock_project), ("Scenes", self.dock_scenes),
                           ("Assets", self.dock_assets), ("Console", self.dock_console)):
            a = dock.toggleViewAction()
            m_view.addAction(a)

    def _statusbar(self) -> None:
        self.status_label = QtWidgets.QLabel("ready")
        self.statusBar().addWidget(self.status_label, 1)
        self.statusBar().addPermanentWidget(QtWidgets.QLabel(f"GoBrew {VERSION} — OneLua v4 — PSP Go"))

    # ------------------------------------------------------ project tree
    def refresh_tree(self) -> None:
        self.tree.clear()
        root = QtWidgets.QTreeWidgetItem(["psp/"])
        root.setForeground(0, QtGui.QBrush(QtGui.QColor(ACCENT)))
        self.tree.addTopLevelItem(root)

        def add_dir(parent, path: pathlib.Path, depth: int = 0):
            if depth > 3:
                return
            for sub in sorted(path.iterdir(), key=lambda x: (x.is_file(), x.name.lower())):
                if sub.name.startswith("."):
                    continue
                label = sub.name + ("/" if sub.is_dir() else "")
                item = QtWidgets.QTreeWidgetItem([label])
                if sub.is_dir():
                    item.setForeground(0, QtGui.QBrush(QtGui.QColor(GOLD)))
                    parent.addChild(item)
                    add_dir(item, sub, depth + 1)
                else:
                    item.setData(0, QtCore.Qt.ItemDataRole.UserRole, str(sub))
                    if sub.suffix == ".lua":
                        item.setForeground(0, QtGui.QBrush(QtGui.QColor(ACCENT)))
                    parent.addChild(item)

        psp = APP / "psp"
        if psp.exists():
            add_dir(root, psp)
        root.setExpanded(True)
        QtCore.QTimer.singleShot(8000, self.refresh_tree)

    def _tree_open(self, item: QtWidgets.QTreeWidgetItem, _col: int) -> None:
        path = item.data(0, QtCore.Qt.ItemDataRole.UserRole)
        if not path:
            return
        p = pathlib.Path(path)
        if p.suffix.lower() in (".lua", ".json", ".obj", ".xml", ".md", ".py", ".txt"):
            rel = p.relative_to(APP).as_posix()
            idx = self.editor_combo.findText(rel)
            if idx < 0:
                self.editor_combo.addItem(rel)
                idx = self.editor_combo.count() - 1
            self.editor_combo.setCurrentIndex(idx)
            self.editor_load()
            tabs = self.centralWidget()
            if isinstance(tabs, QtWidgets.QTabWidget):
                tabs.setCurrentIndex(1)

    # ------------------------------------------------------------- scenes
    def refresh_scenes(self) -> None:
        self.scenes_list.clear()
        gdir = APP / "psp" / "game"
        if gdir.exists():
            for p in sorted(gdir.glob("*.lua")):
                self.scenes_list.addItem(p.stem)
        QtCore.QTimer.singleShot(9000, self.refresh_scenes)

    def scene_open(self) -> None:
        it = self.scenes_list.currentItem()
        if not it:
            return
        rel = f"psp/game/{it.text()}.lua"
        idx = self.editor_combo.findText(rel)
        if idx < 0:
            self.editor_combo.addItem(rel)
            idx = self.editor_combo.count() - 1
        self.editor_combo.setCurrentIndex(idx)
        self.editor_load()
        tabs = self.centralWidget()
        if isinstance(tabs, QtWidgets.QTabWidget):
            tabs.setCurrentIndex(1)

    def scene_push(self, reload_after: bool = False) -> None:
        it = self.scenes_list.currentItem()
        if not it:
            self.set_status("выбери сцену", GOLD)
            return
        local = APP / "psp" / "game" / f"{it.text()}.lua"
        self._push_file(local, f"game/{it.text()}.lua", reload_after)

    def scene_push_reload(self) -> None:
        self.scene_push(reload_after=True)

    def scene_switch(self) -> None:
        it = self.scenes_list.currentItem()
        if not it:
            return
        self.eval_edit.setText(f"GB.scenes.switch('{it.text()}')")
        self.eval_run()

    def scene_new(self) -> None:
        name, ok = QtWidgets.QInputDialog.getText(
            self, "New scene", "Имя сцены (латиница, например boss_fight):")
        if not ok or not name:
            return
        import re  # noqa: PLC0415
        name = re.sub(r"[^a-z0-9_]", "", name.lower())
        if not name:
            return
        kind = "3d" if QtWidgets.QMessageBox.question(
            self, "New scene", "Это 3D-сцена?") == QtWidgets.QMessageBox.StandardButton.Yes else "2d"
        from gobrew_mcp import tool_scene_scaffold  # noqa: PLC0415
        res = tool_scene_scaffold({"name": name, "kind": kind})
        text = res["content"][0]["text"]
        self.set_status(text.splitlines()[0], DANGER if res.get("isError") else ACCENT)
        self.refresh_scenes()
        self.refresh_tree()
        rel = f"psp/game/{name}.lua"
        if (APP / rel).exists():
            self.editor_combo.addItem(rel)
            self.editor_combo.setCurrentIndex(self.editor_combo.count() - 1)
            self.editor_load()

    # ------------------------------------------------------------- editor
    def editor_files_refresh(self) -> None:
        cur = self.editor_combo.currentText()
        files = []
        psp = APP / "psp"
        if psp.exists():
            for p in sorted(psp.rglob("*.lua")):
                files.append(p.relative_to(APP).as_posix())
        if list(self.editor_combo.itemText(i) for i in range(self.editor_combo.count())) != files:
            self.editor_combo.clear()
            self.editor_combo.addItems(files)
            if cur:
                idx = self.editor_combo.findText(cur)
                self.editor_combo.setCurrentIndex(max(0, idx))
        QtCore.QTimer.singleShot(12000, self.editor_files_refresh)

    def editor_load(self) -> None:
        rel = self.editor_combo.currentText()
        if not rel:
            return
        p = APP / rel
        if not p.exists():
            self.set_status(f"нет файла: {rel}", DANGER)
            return
        self.editor_path = p
        self.editor.setPlainText(p.read_text(encoding="utf-8", errors="replace"))
        self.set_status(f"loaded {rel}", ACCENT)

    def editor_save(self, push: bool = False, reload_after: bool = False) -> None:
        if not self.editor_path:
            self.set_status("нет открытого файла", GOLD)
            return
        self.editor_path.write_text(self.editor.toPlainText().rstrip() + "\n", encoding="utf-8")
        self.set_status(f"saved {self.editor_path.name}", ACCENT)
        if push:
            remote = self.editor_path.relative_to(APP / "psp").as_posix()
            self._push_file(self.editor_path, remote, reload_after)

    # ---------------------------------------------------------- push util
    def _push_file(self, local: pathlib.Path, remote: str, reload_after: bool = False) -> None:
        data = local.read_bytes()
        self.set_status(f"push {remote} ({len(data)} b)...")
        b = self.bridge()

        def fn():
            out = b.push(remote, data)
            if reload_after:
                out += " | " + b.reload()
            return out

        def cb(status, payload):
            if status == "err":
                self.set_status(str(payload), DANGER)
                QtWidgets.QMessageBox.critical(self, "Push", str(payload))
            else:
                self.set_status(str(payload), ACCENT)
        self.worker(fn, cb)

    # ------------------------------------------------------------- console
    def console_append(self, text: str, color: str = "#dfe3ea") -> None:
        self.console.appendHtml(f'<span style="color:{color}">{text}</span>')

    def _auto_log(self) -> None:
        if self.busy or not self.isVisible():
            return
        self.busy = True
        b = self.bridge()

        def fn():
            return b.ping() + "\x1f" + b.logs(30)

        def cb(status, payload):
            self.busy = False
            if status != "ok":
                self.set_status(str(payload), DANGER)
                return
            head, _, tail = str(payload).partition("\x1f")
            if "scene=" in head:
                self.set_status(head.strip(), ACCENT)
            else:
                self.set_status(head.strip(), DANGER)
            self.console_append(tail.strip() or "(empty log)")
        self.worker(fn, cb)

    def eval_run(self) -> None:
        code = self.eval_edit.text().strip()
        if not code:
            return
        self.console_append(f">>> {code}", GOLD)
        b = self.bridge()

        def fn():
            return b.eval(code)

        def cb(status, payload):
            out = str(payload)
            color = "#dfe3ea"
            if status == "err":
                out = f"ERROR: {payload}"
                color = DANGER
            self.console_append(out, color)
            self.set_status("eval ok" if status == "ok" else "eval failed",
                            ACCENT if status == "ok" else DANGER)
        self.worker(fn, cb)

    # ---------------------------------------------------------- viewport
    def _auto_shot(self) -> None:
        if self.busy or not (self.shot_auto.isChecked() and self.isVisible()):
            return
        self.busy = True
        b = self.bridge()

        def fn():
            return b.screenshot()

        def cb(status, payload):
            self.busy = False
            if status != "ok":
                self.set_status(str(payload), DANGER)
                return
            pix = QtGui.QPixmap()
            pix.loadFromData(payload, "PNG")
            self._shot_pixmap = pix
            self.viewport.setPixmap(pix.scaled(
                self.viewport.size(), QtCore.Qt.AspectRatioMode.KeepAspectRatio,
                QtCore.Qt.TransformationMode.FastTransformation))
            self.set_status("live frame ok", ACCENT)
        self.worker(fn, cb)

    def on_shot_manual(self) -> None:
        if self.busy:
            return
        self.busy = True
        b = self.bridge()

        def fn():
            return b.screenshot()

        def cb(status, payload):
            self.busy = False
            if status != "ok":
                self.set_status(str(payload), DANGER)
                QtWidgets.QMessageBox.critical(self, "Screenshot", str(payload))
                return
            pix = QtGui.QPixmap()
            pix.loadFromData(payload, "PNG")
            self._shot_pixmap = pix
            self.viewport.setPixmap(pix.scaled(
                self.viewport.size(), QtCore.Qt.AspectRatioMode.KeepAspectRatio,
                QtCore.Qt.TransformationMode.FastTransformation))
            self._last_shot = payload
            self.set_status(f"screenshot {len(payload)} bytes", ACCENT)
        self.worker(fn, cb)

    def on_shot_save(self) -> None:
        png = getattr(self, "_last_shot", None)
        if not png:
            self.set_status("сначала Grab", GOLD)
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save screenshot",
                                                        "gobrew_shot.png", "PNG (*.png)")
        if path:
            pathlib.Path(path).write_bytes(png)
            self.set_status(f"saved {path}", ACCENT)

    # -------------------------------------------------------------- assets
    def refresh_assets(self) -> None:
        self.assets_list.clear()
        adir = APP / "psp" / "assets"
        if adir.exists():
            for p in sorted(adir.rglob("*")):
                if p.is_file():
                    self.assets_list.addItem(f"{p.relative_to(adir).as_posix()}  ({p.stat().st_size} b)")
        QtCore.QTimer.singleShot(11000, self.refresh_assets)

    def asset_preview(self) -> None:
        row = self.assets_list.currentRow()
        if row < 0:
            return
        rel = self.assets_list.item(row).text().rsplit("  (", 1)[0]
        p = APP / "psp" / "assets" / rel
        if p.suffix.lower() not in (".png", ".jpg", ".gif", ".bmp"):
            return
        pix = QtGui.QPixmap(str(p))
        if not pix.isNull():
            self._asset_pix = pix
            self.preview.setPixmap(pix.scaled(
                self.preview.size(), QtCore.Qt.AspectRatioMode.KeepAspectRatio,
                QtCore.Qt.TransformationMode.FastTransformation))

    def asset_convert(self) -> None:
        src, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Картинка с ПК", "", "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp)")
        if not src:
            return
        scale, ok = QtWidgets.QInputDialog.getDouble(
            self, "Scale", "Масштаб 0..1 (1 = автоподгон под 512):", 1.0, 0.05, 1.0, 2)
        if not ok:
            return
        from convert_assets import convert  # noqa: PLC0415
        out = APP / "psp" / "assets" / pathlib.Path(src).name
        try:
            msg = convert(pathlib.Path(src), out, max_w=512, max_h=512,
                          scale=scale if scale < 1.0 else None)
        except Exception as e:  # noqa: BLE001
            QtWidgets.QMessageBox.critical(self, "Convert", str(e))
            return
        self.set_status(msg, ACCENT)
        self.refresh_assets()

    # ------------------------------------------------------- toolbar acts
    def on_ping(self) -> None:
        self.set_status("ping...")
        b = self.bridge()

        def fn():
            return b.ping()

        def cb(status, payload):
            self.set_status(str(payload), ACCENT if status == "ok" else DANGER)
            self.console_append(str(payload), ACCENT if status == "ok" else DANGER)
        self.worker(fn, cb)

    def on_reload(self) -> None:
        if QtWidgets.QMessageBox.question(
                self, "Reload", "Перезапустить хоумбрю на PSP?") != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        b = self.bridge()

        def fn():
            return b.reload()

        def cb(status, payload):
            self.set_status(str(payload) + " (подожди ~3с)", ACCENT)
        self.worker(fn, cb)

    def on_deploy(self) -> None:
        if QtWidgets.QMessageBox.question(
                self, "Deploy", "Залить всю папку psp/ на PSP и перезапустить игру?") != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        self.set_status("deploy...")

        def fn():
            br = self.bridge()
            done = br.deploy(APP / "psp")
            br.reload()
            return f"deployed {len(done)} files + reload"

        def cb(status, payload):
            self.set_status(str(payload), ACCENT if status == "ok" else DANGER)
            self.console_append(str(payload), ACCENT if status == "ok" else DANGER)
        self.worker(fn, cb)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    smoke = "--smoke" in argv
    app = QtWidgets.QApplication(argv)
    app.setStyle("Fusion")
    app.setPalette(dark_palette())
    app.setStyleSheet(QSS)
    win = Studio(smoke=smoke)
    win.show()
    # стартовая подгрузка списка файлов редактора
    QtCore.QTimer.singleShot(600, win.editor_files_refresh)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
