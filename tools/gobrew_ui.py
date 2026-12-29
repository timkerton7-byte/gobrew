#!/usr/bin/env python3
"""
GOBREW :: tools/gobrew_ui.py
GoBrew Workbench — настольный UI движка: подключение к PSP, живой лог,
EVAL-консоль, менеджер сцен, редактор Lua, скриншоты, ассеты.

Запуск: gobrew ui   (или двойной клик по exe)
Смоук-тест без взаимодействия: gobrew ui --smoke
"""
from __future__ import annotations

import io
import json
import os
import pathlib
import queue
import re
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from gobrew_common import app_root
from gobrew_bridge import BridgeError, GobrewBridge

APP = app_root()

# ------------------------------------------------------------------ тема
C = {
    "bg":      "#16181f",
    "panel":   "#1e222c",
    "panel2":  "#232833",
    "text":    "#12141a",
    "fg":      "#e6e8ef",
    "gray":    "#8a8f9c",
    "accent":  "#40dca0",
    "accent2": "#ffaa3c",
    "gold":    "#ffd640",
    "danger":  "#ff5c5c",
    "blue":    "#5aa0ff",
    "sel":     "#2b4a3e",
}
MONO = ("Consolas", 10)
MONO_B = ("Consolas", 10, "bold")
UI_F = ("Segoe UI", 9)
UI_FB = ("Segoe UI", 9, "bold")
UI_T = ("Segoe UI", 14, "bold")


def style_setup() -> None:
    st = ttk.Style()
    try:
        st.theme_use("clam")
    except tk.TclError:
        pass
    st.configure(".", background=C["bg"], foreground=C["fg"], fieldbackground=C["text"],
                 font=UI_F, bordercolor=C["panel2"], lightcolor=C["panel"], darkcolor=C["bg"])
    st.configure("TFrame", background=C["bg"])
    st.configure("Panel.TFrame", background=C["panel"])
    st.configure("TLabel", background=C["bg"], foreground=C["fg"])
    st.configure("Panel.TLabel", background=C["panel"], foreground=C["fg"])
    st.configure("Gray.TLabel", background=C["bg"], foreground=C["gray"])
    st.configure("Title.TLabel", background=C["bg"], foreground=C["accent"], font=UI_T)
    st.configure("TButton", background=C["panel2"], foreground=C["fg"], padding=(10, 5))
    st.map("TButton",
           background=[("active", C["sel"]), ("disabled", C["panel"])],
           foreground=[("disabled", C["gray"])])
    st.configure("Accent.TButton", background=C["accent"], foreground="#0c1310")
    st.map("Accent.TButton", background=[("active", "#5ce8b6"), ("disabled", C["panel2"])],
           foreground=[("disabled", C["gray"])])
    st.configure("Gold.TButton", background=C["accent2"], foreground="#241503")
    st.map("Gold.TButton", background=[("active", "#ffc06a")])
    st.configure("TEntry", fieldbackground=C["text"], foreground=C["fg"], insertcolor=C["fg"])
    st.configure("TCombobox", fieldbackground=C["text"], foreground=C["fg"],
                 arrowcolor=C["accent"])
    st.configure("TNotebook", background=C["bg"], borderwidth=0)
    st.configure("TNotebook.Tab", background=C["panel"], foreground=C["gray"],
                 padding=(16, 7))
    st.map("TNotebook.Tab",
           background=[("selected", C["panel2"])],
           foreground=[("selected", C["accent"])])
    st.configure("Switch.TCheckbutton", background=C["bg"], foreground=C["fg"])
    st.map("Switch.TCheckbutton", background=[("active", C["bg"])])
    st.configure("Horizontal.TProgressbar", background=C["accent"], troughcolor=C["panel"])


class App:
    def __init__(self, root: tk.Tk, smoke: bool = False) -> None:
        self.root = root
        self.q: queue.Queue = queue.Queue()
        self.busy = False
        self._shot_img = None      # держим ссылку, иначе GC
        self._preview_img = None

        root.title("GoBrew Workbench")
        root.geometry("1020x700")
        root.configure(bg=C["bg"])
        try:
            from PIL import Image  # noqa: PLC0415
            icon_path = APP / "packaging" / "icon.png"
            if icon_path.exists():
                from PIL import ImageTk  # noqa: PLC0415
                self._icon = ImageTk.PhotoImage(Image.open(icon_path))
                root.iconphoto(True, self._icon)
        except Exception:  # noqa: BLE001
            pass

        style_setup()
        self._build_toolbar()
        self._build_tabs()
        self._build_statusbar()

        self._load_config()
        self.root.after(120, self._pump)
        self.root.after(400, self.refresh_scenes)
        self.root.after(400, self.refresh_editor_files)
        self.root.after(400, self.refresh_assets)
        self.root.after(1500, self._auto_poll)
        if smoke:
            self.root.after(1500, root.destroy)

    # ------------------------------------------------------------ async
    def worker(self, fn, cb):
        def run():
            try:
                self.q.put((cb, ("ok", fn())))
            except Exception as e:  # noqa: BLE001
                self.q.put((cb, ("err", e)))
        threading.Thread(target=run, daemon=True).start()

    def _pump(self):
        try:
            while True:
                cb, (status, payload) = self.q.get_nowait()
                try:
                    cb(status, payload)
                except Exception as e:  # noqa: BLE001
                    self.set_status(f"ui error: {e}", C["danger"])
        except queue.Empty:
            pass
        self.root.after(120, self._pump)

    # ---------------------------------------------------------- helpers
    def bridge(self) -> GobrewBridge:
        return GobrewBridge(
            host=self.host_var.get().strip() or "127.0.0.1",
            port=int(self.port_var.get() or 7777),
            timeout=float(self.timeout_var.get() or 8),
        )

    def set_status(self, text: str, color: str | None = None) -> None:
        self.status_lbl.config(text="  " + text,
                               foreground=color or C["gray"])

    def local_log(self, msg: str) -> None:
        self.set_status(str(msg))

    def _load_config(self) -> None:
        try:
            cfg = json.loads((APP / "gobrew.json").read_text(encoding="utf-8"))
            psp = cfg.get("psp", {})
            self.host_var.set(psp.get("host", "192.168.1.77"))
            self.port_var.set(str(psp.get("port", 7777)))
            self.timeout_var.set(str(psp.get("timeout", 8)))
        except Exception:  # noqa: BLE001
            pass

    def save_config(self) -> None:
        try:
            cfg = json.loads((APP / "gobrew.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            cfg = {"psp": {}, "project": {"name": "gobrew", "psp_dir": "psp", "docs_dir": "docs"}}
        cfg.setdefault("psp", {})
        cfg["psp"]["host"] = self.host_var.get().strip()
        cfg["psp"]["port"] = int(self.port_var.get() or 7777)
        cfg["psp"]["timeout"] = int(self.timeout_var.get() or 8)
        (APP / "gobrew.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False), "utf-8")
        self.set_status("config saved", C["accent"])

    # ---------------------------------------------------------- toolbar
    def _build_toolbar(self) -> None:
        bar = ttk.Frame(self.root, style="Panel.TFrame")
        bar.pack(fill="x")
        ttk.Label(bar, text=" GOBREW ", style="Title.TLabel",
                  background=C["panel"]).pack(side="left", padx=(10, 4), pady=8)
        ttk.Label(bar, text="workbench", style="Panel.TLabel",
                  foreground=C["gray"]).pack(side="left", padx=(0, 14))

        ttk.Label(bar, text="host", style="Panel.TLabel",
                  foreground=C["gray"]).pack(side="left")
        self.host_var = tk.StringVar(value="192.168.1.77")
        ttk.Entry(bar, textvariable=self.host_var, width=14).pack(side="left", padx=(4, 8))
        ttk.Label(bar, text="port", style="Panel.TLabel",
                  foreground=C["gray"]).pack(side="left")
        self.port_var = tk.StringVar(value="7777")
        ttk.Entry(bar, textvariable=self.port_var, width=6).pack(side="left", padx=(4, 8))
        self.timeout_var = tk.StringVar(value="8")

        ttk.Button(bar, text="Ping", style="Accent.TButton",
                   command=self.on_ping).pack(side="left", padx=2)
        ttk.Button(bar, text="Deploy psp/", style="Gold.TButton",
                   command=self.on_deploy).pack(side="left", padx=2)
        ttk.Button(bar, text="Reload", command=self.on_reload).pack(side="left", padx=2)
        ttk.Button(bar, text="Save config", command=self.save_config).pack(side="left", padx=2)

    # ---------------------------------------------------------- statusbar
    def _build_statusbar(self) -> None:
        bar = ttk.Frame(self.root, style="Panel.TFrame", height=26)
        bar.pack(fill="x", side="bottom")
        self.status_lbl = ttk.Label(bar, text="  ready", style="Panel.TLabel",
                                    foreground=C["gray"])
        self.status_lbl.pack(side="left", fill="x", expand=True, pady=4)
        ver = "v0.2.0"
        ttk.Label(bar, text=f"GoBrew {ver}   ", style="Panel.TLabel",
                  foreground=C["gray"]).pack(side="right")

    # -------------------------------------------------------------- tabs
    def _build_tabs(self) -> None:
        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=8, pady=8)
        self.nb = nb
        self._tab_console(nb)
        self._tab_scenes(nb)
        self._tab_editor(nb)
        self._tab_screenshot(nb)
        self._tab_assets(nb)

    # ------------------------------------------------------------ console
    def _tab_console(self, nb: ttk.Notebook) -> None:
        fr = ttk.Frame(nb)
        nb.add(fr, text=" Console ")

        top = ttk.Frame(fr)
        top.pack(fill="x", padx=8, pady=(8, 4))
        ttk.Label(top, text="eval:", foreground=C["accent"]).pack(side="left")
        self.eval_var = tk.StringVar()
        ent = ttk.Entry(top, textvariable=self.eval_var, font=MONO)
        ent.pack(side="left", fill="x", expand=True, padx=6)
        ent.bind("<Return>", lambda e: self.on_eval())
        ttk.Button(top, text="Run (Enter)", style="Accent.TButton",
                   command=self.on_eval).pack(side="left", padx=2)

        self.log_auto = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="auto logs", variable=self.log_auto,
                        style="Switch.TCheckbutton").pack(side="left", padx=8)
        ttk.Button(top, text="Refresh", command=self.on_logs).pack(side="left", padx=2)
        ttk.Button(top, text="Clear", command=lambda: self._set_log("")).pack(side="left", padx=2)

        self.eval_out = tk.Text(fr, height=5, bg=C["text"], fg=C["gold"], font=MONO,
                                relief="flat", insertbackground=C["fg"])
        self.eval_out.pack(fill="x", padx=8, pady=(4, 8))
        self.eval_out.insert("1.0", " # результат EVAL появится здесь\n")

        ttk.Label(fr, text="engine log (psp)", foreground=C["gray"]).pack(anchor="w", padx=8)
        self.log_txt = tk.Text(fr, bg=C["text"], fg=C["fg"], font=MONO, relief="flat",
                               insertbackground=C["fg"])
        self.log_txt.pack(fill="both", expand=True, padx=8, pady=(2, 8))
        self.log_txt.tag_config("warn", foreground=C["accent2"])
        self.log_txt.tag_config("err", foreground=C["danger"])

    def _set_log(self, text: str) -> None:
        self.log_txt.config(state="normal")
        self.log_txt.delete("1.0", "end")
        for line in text.splitlines():
            tag = None
            low = line.lower()
            if "fail" in low or "error" in low or "fatal" in low or "crash" in low:
                tag = "err"
            elif "scene" in low or "bridge" in low or "push" in low:
                tag = "warn"
            self.log_txt.insert("end", line + "\n", tag)
        self.log_txt.config(state="disabled")
        self.log_txt.see("end")

    def on_eval(self) -> None:
        code = self.eval_var.get().strip()
        if not code:
            return
        self.set_status("eval...")
        b = self.bridge()

        def fn():
            return b.eval(code)

        def cb(status, payload):
            out = str(payload)
            if status == "err":
                out = f"ERROR: {payload}"
                self.set_status("eval failed", C["danger"])
            else:
                self.set_status("eval ok", C["accent"])
            self.eval_out.config(state="normal")
            self.eval_out.delete("1.0", "end")
            self.eval_out.insert("1.0", out)
            self.eval_out.config(state="normal")
        self.worker(fn, cb)

    def on_logs(self) -> None:
        b = self.bridge()

        def fn():
            return b.logs(80)

        def cb(status, payload):
            if status == "ok":
                self._set_log(str(payload))
                self.set_status("log updated", C["accent"])
            else:
                self.set_status(str(payload), C["danger"])
        self.worker(fn, cb)

    def _auto_poll(self) -> None:
        if self.log_auto.get() and not self.busy:
            self.busy = True
            b = self.bridge()

            def fn():
                try:
                    return b.ping() + "\n---\n" + b.logs(30)
                finally:
                    pass

            def cb(status, payload):
                self.busy = False
                if status == "ok":
                    head, _, tail = str(payload).partition("\n---\n")
                    self._set_log(tail)
                    self.set_status(head.strip(), C["accent"] if "scene=" in head else C["gray"])
                else:
                    self.set_status(str(payload), C["danger"])
            self.worker(fn, cb)
        self.root.after(2000, self._auto_poll)

    # ------------------------------------------------------------- scenes
    def _tab_scenes(self, nb: ttk.Notebook) -> None:
        fr = ttk.Frame(nb)
        nb.add(fr, text=" Scenes ")
        left = ttk.Frame(fr)
        left.pack(side="left", fill="y", padx=8, pady=8)
        ttk.Label(left, text="psp/game/*.lua", foreground=C["gray"]).pack(anchor="w")
        self.scenes_lst = tk.Listbox(left, bg=C["text"], fg=C["fg"], font=MONO,
                                     width=30, relief="flat", selectbackground=C["sel"],
                                     activestyle="none")
        self.scenes_lst.pack(fill="y", expand=True, pady=4)
        self.scenes_lst.bind("<Double-Button-1>", lambda e: self.on_scene_open())

        right = ttk.Frame(fr)
        right.pack(side="left", fill="both", expand=True, padx=8, pady=8)
        for text, cmd, sty in (
            ("Open in editor tab", self.on_scene_open, None),
            ("Open in system editor", self.on_scene_open_external, None),
            ("Push to PSP", self.on_scene_push, None),
            ("Push + Reload", self.on_scene_push_reload, "Gold.TButton"),
            ("Switch scene on PSP", self.on_scene_switch, "Accent.TButton"),
        ):
            ttk.Button(right, text=text, command=cmd, style=sty).pack(fill="x", pady=3)
        ttk.Separator(right).pack(fill="x", pady=8)
        ttk.Button(right, text="+ New scene...", command=self.on_scene_new).pack(fill="x", pady=3)
        ttk.Label(right, foreground=C["gray"], justify="left", text=(
            "Сцены в psp/game/*.lua грузятся\n"
            "на PSP автоматически при старте.\n"
            "Push кладёт файл на консоль по WiFi,\n"
            "Switch активирует сцену сразу (EVAL).\n"
            "Полное применение правок движка — Reload."
        )).pack(anchor="w", pady=6)

    def refresh_scenes(self) -> None:
        self.scenes_lst.delete(0, "end")
        gdir = APP / "psp" / "game"
        if gdir.exists():
            for p in sorted(gdir.glob("*.lua")):
                self.scenes_lst.insert("end", p.name)
        self.root.after(4000, self.refresh_scenes)

    def _selected_scene(self) -> str | None:
        sel = self.scenes_lst.curselection()
        return self.scenes_lst.get(sel[0]) if sel else None

    def on_scene_open(self) -> None:
        name = self._selected_scene()
        if not name:
            return
        self.editor_var.set(f"psp/game/{name}")
        self.on_editor_load()

    def on_scene_open_external(self) -> None:
        name = self._selected_scene()
        if not name:
            return
        try:
            os.startfile(APP / "psp" / "game" / name)  # type: ignore[attr-defined]  # noqa: S606
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("GoBrew", str(e))

    def on_scene_push(self, reload_after: bool = False) -> None:
        name = self._selected_scene()
        if not name:
            self.set_status("выбери сцену в списке", C["accent2"])
            return
        self._push_file(APP / "psp" / "game" / name, f"game/{name}", reload_after)

    def on_scene_push_reload(self) -> None:
        self.on_scene_push(reload_after=True)

    def on_scene_switch(self) -> None:
        name = self._selected_scene()
        if not name:
            return
        scene = name[:-4] if name.endswith(".lua") else name
        self.eval_var.set(f"GB.scenes.switch('{scene}')")
        self.on_eval()

    def on_scene_new(self) -> None:
        name = simpledialog.askstring("New scene", "Имя сцены (латиница, например boss_fight):",
                                      parent=self.root)
        if not name:
            return
        name = re.sub(r"[^a-z0-9_]", "", name.lower())
        if not name:
            return
        kind = "3d" if messagebox.askyesno("New scene", "Это 3D-сцена? (Да = 3D, Нет = 2D)",
                                           parent=self.root) else "2d"
        from gobrew_mcp import tool_scene_scaffold  # noqa: PLC0415
        res = tool_scene_scaffold({"name": name, "kind": kind})
        text = res["content"][0]["text"]
        self.set_status(text.splitlines()[0], C["danger" if res.get("isError") else C["accent"]])
        self.refresh_scenes()
        self.editor_var.set(f"psp/game/{name}.lua")
        self.on_editor_load()

    # ------------------------------------------------------------- editor
    def _tab_editor(self, nb: ttk.Notebook) -> None:
        fr = ttk.Frame(nb)
        nb.add(fr, text=" Editor ")
        top = ttk.Frame(fr)
        top.pack(fill="x", padx=8, pady=(8, 4))
        self.editor_var = tk.StringVar()
        self.editor_cmb = ttk.Combobox(top, textvariable=self.editor_var, font=MONO,
                                       width=40, state="readonly")
        self.editor_cmb.pack(side="left")
        self.editor_cmb.bind("<<ComboboxSelected>>", lambda e: self.on_editor_load())
        ttk.Button(top, text="Load", command=self.on_editor_load).pack(side="left", padx=4)
        ttk.Button(top, text="Save", command=lambda: self.on_editor_save(push=False)).pack(side="left", padx=2)
        ttk.Button(top, text="Save + Push", style="Accent.TButton",
                   command=lambda: self.on_editor_save(push=True)).pack(side="left", padx=2)
        ttk.Button(top, text="Save + Push + Reload", style="Gold.TButton",
                   command=lambda: self.on_editor_save(push=True, reload_after=True)).pack(side="left", padx=2)

        self.editor_txt = tk.Text(fr, bg=C["text"], fg=C["fg"], font=MONO, relief="flat",
                                  insertbackground=C["fg"], undo=True, wrap="none",
                                  tabs=("2c",))
        self.editor_txt.pack(fill="both", expand=True, padx=8, pady=(2, 8))

    def refresh_editor_files(self) -> None:
        files = []
        psp = APP / "psp"
        if psp.exists():
            for p in sorted(psp.rglob("*.lua")):
                files.append(p.relative_to(APP).as_posix())
        self._editor_files = files
        self.editor_cmb["values"] = files
        self.root.after(5000, self.refresh_editor_files)

    def on_editor_load(self) -> None:
        rel = self.editor_var.get().strip()
        if not rel:
            return
        p = APP / rel
        if not p.exists():
            self.set_status(f"нет файла: {rel}", C["danger"])
            return
        self.editor_txt.delete("1.0", "end")
        self.editor_txt.insert("1.0", p.read_text(encoding="utf-8", errors="replace"))
        self.set_status(f"loaded {rel}", C["accent"])

    def on_editor_save(self, push: bool = False, reload_after: bool = False) -> None:
        rel = self.editor_var.get().strip()
        if not rel:
            self.set_status("выбери файл сверху", C["accent2"])
            return
        p = APP / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(self.editor_txt.get("1.0", "end").rstrip() + "\n", encoding="utf-8")
        self.set_status(f"saved {rel}", C["accent"])
        if push:
            remote = pathlib.Path(rel).relative_to("psp").as_posix()
            self._push_file(p, remote, reload_after)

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
                self.set_status(str(payload), C["danger"])
                messagebox.showerror("Push", str(payload))
            else:
                self.set_status(str(payload), C["accent"])
        self.worker(fn, cb)

    # --------------------------------------------------------- screenshot
    def _tab_screenshot(self, nb: ttk.Notebook) -> None:
        fr = ttk.Frame(nb)
        nb.add(fr, text=" Screenshot ")
        top = ttk.Frame(fr)
        top.pack(fill="x", padx=8, pady=(8, 4))
        ttk.Button(top, text="Grab", style="Accent.TButton", command=self.on_screenshot).pack(side="left")
        self.shot_auto = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text="auto (2s)", variable=self.shot_auto,
                        style="Switch.TCheckbutton").pack(side="left", padx=10)
        ttk.Button(top, text="Save as...", command=self.on_screenshot_save).pack(side="left", padx=2)
        ttk.Label(top, text="480x272, live с PSP", foreground=C["gray"]).pack(side="left", padx=10)

        self.shot_canvas = tk.Label(fr, bg="#000000", anchor="nw", font=MONO, fg="#3a3f4a",
                                    text="\n\n        no signal\n\n        подключись (Ping) и жми Grab\n        или включи auto (2s)")
        self.shot_canvas.pack(fill="both", expand=True, padx=8, pady=8)
        self._auto_shot()

    def _auto_shot(self) -> None:
        if self.shot_auto.get() and not self.busy:
            self.on_screenshot(silent=True)
        self.root.after(2000, self._auto_shot)

    def on_screenshot(self, silent: bool = False) -> None:
        if self.busy:
            return
        self.busy = True
        b = self.bridge()

        def fn():
            return b.screenshot()

        def cb(status, payload):
            self.busy = False
            if status != "ok":
                if not silent:
                    self.set_status(str(payload), C["danger"])
                return
            self._show_shot(payload)
            if not silent:
                self.set_status(f"screenshot {len(payload)} bytes", C["accent"])
        self.worker(fn, cb)

    def _show_shot(self, png: bytes) -> None:
        try:
            from PIL import Image, ImageTk  # noqa: PLC0415
            img = Image.open(io.BytesIO(png)).convert("RGB")
            img = img.resize((960, 544), Image.NEAREST)
            self._shot_img = ImageTk.PhotoImage(img)
            self.shot_canvas.config(image=self._shot_img, text="")
            self._last_shot = png
        except Exception as e:  # noqa: BLE001
            self.set_status(f"PIL: {e} (поставь pillow)", C["danger"])

    def on_screenshot_save(self) -> None:
        png = getattr(self, "_last_shot", None)
        if not png:
            self.set_status("сначала Grab", C["accent2"])
            return
        path = filedialog.asksaveasfilename(defaultextension=".png",
                                            initialfile="gobrew_shot.png")
        if path:
            pathlib.Path(path).write_bytes(png)
            self.set_status(f"saved {path}", C["accent"])

    # -------------------------------------------------------------- assets
    def _tab_assets(self, nb: ttk.Notebook) -> None:
        fr = ttk.Frame(nb)
        nb.add(fr, text=" Assets ")
        left = ttk.Frame(fr)
        left.pack(side="left", fill="y", padx=8, pady=8)
        ttk.Label(left, text="psp/assets", foreground=C["gray"]).pack(anchor="w")
        self.assets_lst = tk.Listbox(left, bg=C["text"], fg=C["fg"], font=MONO,
                                     width=36, relief="flat", selectbackground=C["sel"],
                                     activestyle="none")
        self.assets_lst.pack(fill="y", expand=True, pady=4)
        self.assets_lst.bind("<<ListboxSelect>>", lambda e: self.on_asset_preview())
        ttk.Button(left, text="Convert PC image...", style="Accent.TButton",
                   command=self.on_asset_convert).pack(fill="x", pady=(6, 2))
        ttk.Label(left, foreground=C["gray"], justify="left", text=(
            "PNG для OneLua: максимум 512x512.\n"
            "Спрайты — сетка кадров WxH,\n"
            "тайлсеты — ширина 8/16/32/64/128/256/512."
        )).pack(anchor="w", pady=6)

        right = ttk.Frame(fr)
        right.pack(side="left", fill="both", expand=True, padx=8, pady=8)
        self.preview_lbl = tk.Label(right, bg="#000000", text="preview", fg="#44444c")
        self.preview_lbl.pack(fill="both", expand=True)

    def refresh_assets(self) -> None:
        sel = self.assets_lst.curselection()
        self.assets_lst.delete(0, "end")
        adir = APP / "psp" / "assets"
        if adir.exists():
            for p in sorted(adir.rglob("*")):
                if p.is_file():
                    rel = p.relative_to(adir).as_posix()
                    self.assets_lst.insert("end", f"{rel}  ({p.stat().st_size} b)")
        if sel and sel[0] < self.assets_lst.size():
            self.assets_lst.selection_set(sel[0])
        self.root.after(6000, self.refresh_assets)

    def on_asset_preview(self) -> None:
        sel = self.assets_lst.curselection()
        if not sel:
            return
        rel = self.assets_lst.get(sel[0]).rsplit("  (", 1)[0]
        p = APP / "psp" / "assets" / rel
        if p.suffix.lower() not in (".png", ".jpg", ".gif", ".bmp"):
            return
        try:
            from PIL import Image, ImageTk  # noqa: PLC0415
            img = Image.open(p).convert("RGB")
            img.thumbnail((520, 400), Image.NEAREST)
            self._preview_img = ImageTk.PhotoImage(img)
            self.preview_lbl.config(image=self._preview_img, text="")
        except Exception as e:  # noqa: BLE001
            self.set_status(f"preview: {e}", C["danger"])

    def on_asset_convert(self) -> None:
        src = filedialog.askopenfilename(
            title="Картинка с ПК",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"), ("All", "*.*")])
        if not src:
            return
        scale = simpledialog.askfloat("Scale", "Масштаб 0..1 (пусто = автоподгон под 512):",
                                      parent=self.root)
        from convert_assets import convert  # noqa: PLC0415
        out = APP / "psp" / "assets" / pathlib.Path(src).name
        try:
            msg = convert(pathlib.Path(src), out, max_w=512, max_h=512,
                          scale=scale if scale else None)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Convert", str(e))
            return
        self.set_status(msg, C["accent"])
        self.refresh_assets()

    # ------------------------------------------------------- toolbar acts
    def on_ping(self) -> None:
        self.set_status("ping...")
        b = self.bridge()

        def fn():
            return b.ping()

        def cb(status, payload):
            self.set_status(str(payload) if status == "ok" else str(payload),
                            C["accent"] if status == "ok" else C["danger"])
        self.worker(fn, cb)

    def on_reload(self) -> None:
        if not messagebox.askyesno("Reload", "Перезапустить хоумбрю на PSP?"):
            return
        b = self.bridge()

        def fn():
            return b.reload()

        def cb(status, payload):
            self.set_status(str(payload) + " (подожди ~3с)", C["accent"])
        self.worker(fn, cb)

    def on_deploy(self) -> None:
        if not messagebox.askyesno("Deploy", "Залить всю папку psp/ на PSP и перезапустить?"):
            return
        self.set_status("deploy...")

        def fn():
            br = self.bridge()
            done = br.deploy(APP / "psp")
            br.reload()
            return f"deployed {len(done)} files + reload"

        def cb(status, payload):
            self.set_status(str(payload), C["accent"] if status == "ok" else C["danger"])
        self.worker(fn, cb)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    smoke = "--smoke" in argv
    root = tk.Tk()
    App(root, smoke=smoke)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
