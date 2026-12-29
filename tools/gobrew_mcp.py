#!/usr/bin/env python3
"""
GOBREW :: tools/gobrew_mcp.py
MCP-сервер (stdio, pure stdlib) для работы ИИ-агентов с проектом GoBrew
и с живой PSP Go через WiFi-мост.

Подключение (OpenCode, opencode.json):
  { "mcp": { "servers": { "gobrew": {
      "type": "local", "command": ["python", "tools/gobrew_mcp.py"] } } } }

Рабочий цикл агента:
  project_read/lua_validate -> psp_push -> psp_screenshot -> psp_logs
  (и psp_reload, если менял не game/-скрипты, а движок/конфиг).
"""
from __future__ import annotations

import base64
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from gobrew_bridge import BridgeError, GobrewBridge, load_config  # noqa: E402
from gobrew_common import app_root  # noqa: E402

ROOT = app_root()

PSP_DIR = ROOT / "psp"
VERSION = "0.3.1"

SCENE_TEMPLATE_2D = '''----------------------------------------------------------------------
-- GOBREW :: game/{name}.lua  (auto-generated scene scaffold)
----------------------------------------------------------------------
local g = GB.gfx
local c = g.colors

local scene = {{}}

function scene.enter(args)
	-- args = таблица, переданная в GB.scenes.switch("{name}", {{...}})
end

function scene.update(dt)
	if GB.input.hit("circle") then
		GB.scenes.switch("menu")
	end
end

function scene.draw()
	screen.clear(c.bg)
	g.text(10, 10, "{name}", 1, c.accent)
end

GB.scenes.register("{name}", scene)
'''

SCENE_TEMPLATE_3D = '''----------------------------------------------------------------------
-- GOBREW :: game/{name}.lua  (auto-generated 3D scene scaffold)
----------------------------------------------------------------------
local g = GB.gfx
local c = g.colors
local D = GB.g3d

local scene = {{}}
local model, cam, t = nil, nil, 0

function scene.enter(args)
	if not D.begin() then
		GB.scenes.switch("menu")
		return
	end
	model = D.loadobj("assets/models/cube.obj")
	cam = D.newcam()
	t = 0
end

function scene.exit()
	D.finish()
end

function scene.update(dt)
	t = t + dt
	if GB.input.hit("circle") then
		GB.scenes.switch("menu")
		return
	end
	if model then
		pcall(model3d.rotation, model, 1, {{ t * 50, t * 35, 0 }})
	end
	D.orbitCam(cam, t * 0.5, 5, 2, {{ 0, 0.2, 0 }})
end

function scene.draw()
	D.frameStart()
	D.renderstyle("triangles")
	if model then pcall(model3d.render, model, 2) end
	D.hudStart()
	g.text(8, 6, "{name}", 0.8, c.accent)
	g.text(8, g.H - 16, "O: menu", 0.55, c.white)
	D.hudEnd()
	D.frameEnd()
end

GB.scenes.register("{name}", scene)
'''


# ------------------------------------------------------------------ utils
def _safe_rel(path: str) -> pathlib.Path:
    """Путь относительно ROOT, с запретом выхода наружу."""
    p = (ROOT / path).resolve()
    if not str(p).startswith(str(ROOT.resolve())):
        raise ValueError(f"path escapes project root: {path}")
    return p


def _text_result(text: str, is_error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def _which_any(candidates: list[str]) -> str | None:
    for c in candidates:
        w = shutil.which(c)
        if w:
            return w
    return None


def lua_validate(args: dict) -> dict:
    """Проверка синтаксиса Lua: luac/lua, иначе эвристика. args: path|code."""
    path = args.get("path")
    src = args.get("code")
    fname = "<code>"
    if path:
        p = _safe_rel(str(path))
        if not p.exists():
            return _text_result(f"file not found: {path}", True)
        src = p.read_text(encoding="utf-8", errors="replace")
        fname = str(p)

    # 1) настоящий парсер, если найден
    for exe, args in (
        ("luac", ["-p"]),
        ("luac5.1", ["-p"]),
        ("luac5.2", ["-p"]),
        ("lua", ["-e", "assert(loadstring(...))"]),
        ("lua5.1", ["-e", "assert(loadstring(...))"]),
    ):
        w = shutil.which(exe)
        if not w:
            continue
        try:
            if "-p" in args:
                tmp = ROOT / ".tmp_lua_check.lua"
                tmp.write_text(src, encoding="utf-8")
                r = subprocess.run([w, *args, str(tmp)], capture_output=True, text=True, timeout=10)
                tmp.unlink(missing_ok=True)
                cmd_txt = f"{exe} -p"
            else:
                script = f'assert(loadstring([==[{src}]==]))'
                r = subprocess.run([w, "-e", script], capture_output=True, text=True, timeout=10, input=src)
                cmd_txt = exe
            if r.returncode == 0:
                return _text_result(f"OK: {fname} parses clean ({cmd_txt})")
            return _text_result(f"SYNTAX ERROR in {fname}:\n{r.stderr.strip() or r.stdout.strip()}", True)
        except Exception:  # noqa: BLE001
            continue

    # 2) эвристика (нет Lua на машине)
    stripped = re.sub(r"--\[\[.*?\]\]", "", src, flags=re.S)
    stripped = re.sub(r"--[^\n]*", "", stripped)
    stripped = re.sub(r'".*?"', '""', stripped, flags=re.S)
    stripped = re.sub(r"'.*?'", "''", stripped, flags=re.S)
    openers = len(re.findall(r"\bfunction\b|\bif\b|\bfor\b|\bwhile\b|\brepeat\b", stripped))
    closers = len(re.findall(r"\bend\b|\buntil\b", stripped))
    parens = stripped.count("(") - stripped.count(")")
    braces = stripped.count("{") - stripped.count("}")
    problems = []
    if openers != closers:
        problems.append(f"block openers({openers}) != end/until({closers})")
    if parens:
        problems.append(f"unbalanced parentheses ({parens:+d})")
    if braces:
        problems.append(f"unbalanced braces ({braces:+d})")
    note = "NOTE: install Lua (e.g. `winget install DEVCOM.Lua`) for a real syntax check."
    if problems:
        return _text_result(f"PROBABLE problems in {fname} (heuristic, no lua found):\n- " +
                            "\n- ".join(problems) + f"\n{note}", True)
    return _text_result(f"heuristic check passed for {fname} (no real lua parser found).\n{note}")


# ------------------------------------------------------------------ tools
def tool_engine_info(_: dict) -> dict:
    cfg = load_config()
    scenes = sorted((PSP_DIR / "game").glob("*.lua")) if (PSP_DIR / "game").exists() else []
    lines = [
        f"GoBrew v{VERSION} - tiny Lua engine for PSP Go (OneLua v4)",
        f"project root : {ROOT}",
        f"psp side     : {PSP_DIR} (main.lua, engine/, bridge/, game/, assets/)",
        f"psp target   : {cfg['psp']['host']}:{cfg['psp']['port']} (edit gobrew.json or GOBREW_PSP_HOST)",
        f"scenes       : {', '.join(s.stem for s in scenes) or '-'}",
        "",
        "Workflow for agents:",
        "1. edit files in psp/game/ (scene code) or psp/engine/ (engine)",
        "2. lua_validate the file",
        "3. psp_push the file (path relative to psp/, e.g. 'game/play2d.lua')",
        "   scene files hot-apply after psp_reload; use psp_eval to test live",
        "4. psp_screenshot + psp_logs to verify",
    ]
    return _text_result("\n".join(lines))


def tool_engine_api(_: dict) -> dict:
    doc = ROOT / "docs" / "ENGINE.md"
    if doc.exists():
        return _text_result(doc.read_text(encoding="utf-8", errors="replace"))
    return _text_result("docs/ENGINE.md not found", True)


HANDBOOK_PARTS = [
    ("ENGINE.md", "ENGINE + ONELUA API (читать ПЕРВЫМ — это контракт движка)"),
    ("PORTING.md", "PORTING: как переносить игры с ПК"),
    ("AGENT.md", "AGENT: MCP-инструменты, протокол моста, цикл работы"),
    ("INSTALL.md", "INSTALL: установка на PSP Go, WiFi, траблшутинг"),
]


def tool_agent_handbook(_: dict) -> dict:
    """Вся документация проекта одним вызовом — «фул документация» для агентов."""
    parts = []
    for fname, title in HANDBOOK_PARTS:
        p = ROOT / "docs" / fname
        if p.exists():
            parts.append(f"\n\n{'=' * 70}\n# PART: {title}\n{'=' * 70}\n\n"
                         + p.read_text(encoding="utf-8", errors="replace"))
    if not parts:
        return _text_result("docs/ folder not found next to the binary", True)
    head = ("GOBREW AGENT HANDBOOK — полная документация движка.\n"
            "Проект: https://github.com/timkerton7-byte/gobrew\n"
            "Порядок работы: прочти PART ENGINE, потом PORTING/AGENT.\n"
            "Сцены: psp/game/*.lua (грузятся автоматически), эталон — psp/game/play2d.lua.\n")
    return _text_result(head + "\n".join(parts))


def tool_project_list(args: dict) -> dict:
    sub = args.get("subdir", "")
    base = _safe_rel(sub) if sub else ROOT
    out = []
    for p in sorted(base.rglob("*")):
        rel = p.relative_to(ROOT)
        if any(part in (".git", "__pycache__") for part in rel.parts):
            continue
        kind = "dir " if p.is_dir() else f"{p.stat().st_size:>8}"
        out.append(f"{kind}  {rel.as_posix()}")
    return _text_result("\n".join(out) or "(empty)")


def tool_project_read(args: dict) -> dict:
    p = _safe_rel(args["path"])
    if not p.exists():
        return _text_result(f"not found: {args['path']}", True)
    return _text_result(p.read_text(encoding="utf-8", errors="replace"))


def tool_project_write(args: dict) -> dict:
    p = _safe_rel(args["path"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(args["content"], encoding="utf-8")
    n = args["content"].count("\n") + 1
    return _text_result(f"wrote {args['path']} ({n} lines)")


def tool_scene_scaffold(args: dict) -> dict:
    name = re.sub(r"[^a-z0-9_]", "", str(args.get("name", "")).lower())
    if not name:
        return _text_result("need a scene name like 'play2d' or 'level3'", True)
    kind = str(args.get("kind", "2d")).lower()
    tpl = SCENE_TEMPLATE_3D if kind == "3d" else SCENE_TEMPLATE_2D
    path = PSP_DIR / "game" / f"{name}.lua"
    if path.exists() and not args.get("overwrite"):
        return _text_result(f"scene already exists: game/{name}.lua (pass overwrite=true)", True)
    path.write_text(tpl.format(name=name), encoding="utf-8")
    return _text_result(
        f"created game/{name}.lua ({kind} template). "
        "main.lua auto-loads all game/*.lua; switch with GB.scenes.switch(\"" + name + "\")."
    )


def tool_tilemap_from_csv(args: dict) -> dict:
    """CSV/TSV сетка -> Lua-строки для GB.tilemap.load + entities."""
    text = str(args.get("csv", ""))
    sep = "\t" if "\t" in text else ","
    rows = [r for r in (line.strip() for line in text.splitlines()) if r]
    if not rows:
        return _text_result("empty csv", True)
    width = max(len(r.split(sep)) for r in rows)
    out_rows, entities = [], []
    sym_map = {"0": "0", ".": "0", " ": "0"}
    for r, line in enumerate(rows):
        cells = line.split(sep)
        buf = []
        for cc, cell in enumerate(cells):
            cell = cell.strip()
            if cell.lower() in ("p",):
                entities.append(f"P at col {cc}, row {r}")
                buf.append("0")
            elif cell.lower() == "o":
                buf.append("o")
            elif cell.lower() == "f":
                buf.append("F")
            else:
                buf.append(sym_map.get(cell, cell if cell.isdigit() else "0"))
        out_rows.append("".join(buf).ljust(width, "0"))
    lua = "local LEVEL = {\n" + "\n".join(f'\t"{r}",' for r in out_rows) + "\n}\n"
    lua += "\n-- use: GB.tilemap.load{ tile=16, rows=LEVEL,\n"
    lua += "--        solid={ ['1']=true, ['2']=true, ['3']=true },\n"
    lua += "--        tileset='assets/tiles.png' }\n"
    if entities:
        lua += "\n-- entities detected: " + "; ".join(entities) + "\n"
    return _text_result(f"converted {len(out_rows)} rows x {width} cols\n\n{lua}")


def tool_asset_convert(args: dict) -> dict:
    src = _safe_rel(args["src"])
    if not src.exists():
        return _text_result(f"not found: {args['src']}", True)
    out = _safe_rel(args.get("out") or ("psp/assets/" + src.name))
    maxw = int(args.get("max_w", 512))
    maxh = int(args.get("max_h", 512))
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        return _text_result("Pillow is required: pip install pillow", True)
    img = Image.open(src).convert("RGBA")
    scale = min(1.0, maxw / img.width, maxh / img.height)
    if "scale" in args:
        scale = min(scale, float(args["scale"]))
    if scale < 1.0:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.NEAREST)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG")
    return _text_result(f"converted {src.name}: {img.width}x{img.height} -> {out.relative_to(ROOT).as_posix()} "
                        f"(OneLua limit 512x512)")


# ------------------------------------------------------------- PSP tools
def _bridge() -> GobrewBridge:
    return GobrewBridge()


def tool_psp_status(_: dict) -> dict:
    try:
        return _text_result(_bridge().ping())
    except BridgeError as e:
        return _text_result(str(e), True)


def tool_psp_logs(args: dict) -> dict:
    try:
        return _text_result(_bridge().logs(int(args.get("n", 60))))
    except BridgeError as e:
        return _text_result(str(e), True)


def tool_psp_eval(args: dict) -> dict:
    try:
        return _text_result(_bridge().eval(str(args.get("code", "1+1"))))
    except BridgeError as e:
        return _text_result(str(e), True)


def tool_psp_push(args: dict) -> dict:
    remote = str(args["path"]).replace("\\", "/").lstrip("/")
    if ".." in remote:
        return _text_result("bad path", True)
    local = _safe_rel(os.path.join("psp", remote))
    data = local.read_bytes() if local.exists() else str(args.get("content", "")).encode("utf-8")
    try:
        res = _bridge().push(remote, data)
        if args.get("reload"):
            _bridge().reload()
            res += " | reload sent (game will restart)"
        return _text_result(res)
    except BridgeError as e:
        return _text_result(str(e), True)


def tool_psp_pull(args: dict) -> dict:
    try:
        data = _bridge().pull(str(args["path"]))
        return _text_result(data.decode("utf-8", "replace") if len(data) < 200_000
                            else f"(binary, {len(data)} bytes - use bridge CLI to save)")
    except BridgeError as e:
        return _text_result(str(e), True)


def tool_psp_screenshot(_: dict) -> dict:
    try:
        png = _bridge().screenshot()
        out = ROOT / "last_shot.png"
        out.write_bytes(png)
        return {"content": [
            {"type": "image", "data": base64.b64encode(png).decode(), "mimeType": "image/png"},
            {"type": "text", "text": f"screenshot {len(png)} bytes (also saved to last_shot.png)"},
        ]}
    except BridgeError as e:
        return _text_result(str(e), True)


def tool_psp_reload(_: dict) -> dict:
    try:
        return _text_result(_bridge().reload() + " - homebrew restarting, wait ~3s")
    except BridgeError as e:
        return _text_result(str(e), True)


def tool_psp_deploy(_: dict) -> dict:
    try:
        br = _bridge()
        done = br.deploy(PSP_DIR)
        br.reload()
        return _text_result(f"deployed {len(done)} files and sent reload:\n" + "\n".join(done))
    except BridgeError as e:
        return _text_result(str(e), True)


# ------------------------------------------------------------------ spec
TOOLS = [
    {"name": "engine_info", "description": "GoBrew project overview: paths, target PSP, scenes, agent workflow.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "engine_api", "description": "Full engine + OneLua API cheatsheet (docs/ENGINE.md). Read this BEFORE writing scene code.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "agent_handbook", "description": "COMPLETE project documentation in one call (engine API + porting guide + agent workflow + install). Call this if you need the full picture or 'full documentation'.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "project_list", "description": "List project files (optionally under subdir).",
     "inputSchema": {"type": "object", "properties": {"subdir": {"type": "string"}}}},
    {"name": "project_read", "description": "Read a project text file.",
     "inputSchema": {"type": "object", "required": ["path"], "properties": {"path": {"type": "string"}}}},
    {"name": "project_write", "description": "Create/overwrite a project text file.",
     "inputSchema": {"type": "object", "required": ["path", "content"],
                     "properties": {"path": {"type": "string"}, "content": {"type": "string"}}}},
    {"name": "lua_validate", "description": "Syntax-check a Lua file (path) or code string. Real parser if lua/luac installed, else heuristic.",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "code": {"type": "string"}}}},
    {"name": "scene_scaffold", "description": "Generate game/<name>.lua scene template (kind: 2d|3d).",
     "inputSchema": {"type": "object", "required": ["name"],
                     "properties": {"name": {"type": "string"}, "kind": {"type": "string", "enum": ["2d", "3d"]},
                                    "overwrite": {"type": "boolean"}}}},
    {"name": "tilemap_from_csv", "description": "Convert CSV/TSV grid to GoBrew LEVEL rows for GB.tilemap.load.",
     "inputSchema": {"type": "object", "required": ["csv"], "properties": {"csv": {"type": "string"}}}},
    {"name": "asset_convert", "description": "Convert a PC image to PSP-ready PNG (<=512x512, downscales). Requires Pillow.",
     "inputSchema": {"type": "object", "required": ["src"],
                     "properties": {"src": {"type": "string"}, "out": {"type": "string"},
                                    "max_w": {"type": "integer"}, "max_h": {"type": "integer"},
                                    "scale": {"type": "number"}}}},
    {"name": "psp_status", "description": "Ping the GoBrew bridge on PSP (scene, fps, ram, ip).",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "psp_logs", "description": "Read engine log tail from PSP.",
     "inputSchema": {"type": "object", "properties": {"n": {"type": "integer"}}}},
    {"name": "psp_eval", "description": "Run Lua code inside the running game on PSP, return result.",
     "inputSchema": {"type": "object", "required": ["code"], "properties": {"code": {"type": "string"}}}},
    {"name": "psp_push", "description": "Push a project file (psp/<path>) to the PSP. Optional reload=true to restart homebrew.",
     "inputSchema": {"type": "object", "required": ["path"],
                     "properties": {"path": {"type": "string"}, "content": {"type": "string"}, "reload": {"type": "boolean"}}}},
    {"name": "psp_pull", "description": "Read a file back from the PSP (path relative to app root).",
     "inputSchema": {"type": "object", "required": ["path"], "properties": {"path": {"type": "string"}}}},
    {"name": "psp_screenshot", "description": "Grab a PNG screenshot from the PSP screen.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "psp_reload", "description": "Restart the homebrew on PSP (picks up engine/config changes).",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "psp_deploy", "description": "Push the whole psp/ folder to PSP and reload.",
     "inputSchema": {"type": "object", "properties": {}}},
]

DISPATCH = {
    "engine_info": tool_engine_info,
    "engine_api": tool_engine_api,
    "agent_handbook": tool_agent_handbook,
    "project_list": tool_project_list,
    "project_read": tool_project_read,
    "project_write": tool_project_write,
    "lua_validate": lua_validate,
    "scene_scaffold": tool_scene_scaffold,
    "tilemap_from_csv": tool_tilemap_from_csv,
    "asset_convert": tool_asset_convert,
    "psp_status": tool_psp_status,
    "psp_logs": tool_psp_logs,
    "psp_eval": tool_psp_eval,
    "psp_push": tool_psp_push,
    "psp_pull": tool_psp_pull,
    "psp_screenshot": tool_psp_screenshot,
    "psp_reload": tool_psp_reload,
    "psp_deploy": tool_psp_deploy,
}

INSTRUCTIONS = (
    "GoBrew: Lua game engine for PSP Go (OneLua). "
    "Full documentation: call agent_handbook (all docs in one result) or engine_api (API only). "
    "Workflow: read docs first, edit psp/game/*.lua scenes, lua_validate, "
    "psp_push, then psp_screenshot/psp_logs to verify. psp_eval runs Lua live. "
    "PSP must be on WiFi with the game running and bridge enabled. "
    "Docs site: https://timkerton7-byte.github.io/gobrew/"
)


# ------------------------------------------------------------------ core
def handle(msg: dict) -> dict | None:
    method = msg.get("method", "")
    mid = msg.get("id")
    if mid is None:
        return None  # notification
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": msg.get("params", {}).get("protocolVersion", "2024-11-05"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "gobrew", "version": VERSION},
            "instructions": INSTRUCTIONS,
        }}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = msg.get("params", {})
        name = params.get("name", "")
        args = params.get("arguments", {}) or {}
        fn = DISPATCH.get(name)
        if not fn:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool: {name}"}}
        try:
            return {"jsonrpc": "2.0", "id": mid, "result": fn(args)}
        except Exception as e:  # noqa: BLE001
            return {"jsonrpc": "2.0", "id": mid, "result": _text_result(f"{type(e).__name__}: {e}", True)}
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}


def main() -> int:
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            continue
        resp = handle(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
