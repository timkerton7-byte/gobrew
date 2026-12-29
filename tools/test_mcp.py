#!/usr/bin/env python3
"""Разовый smoke-тест gobrew_mcp.py: handshake, tools/list, lua_validate всех Lua-файлов."""
import json
import subprocess
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

lua_files = [str(p.relative_to(ROOT)).replace("\\", "/")
             for p in (ROOT / "psp").rglob("*.lua")]

msgs = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
]
mid = 10
for f in lua_files:
    msgs.append({"jsonrpc": "2.0", "id": mid, "method": "tools/call",
                 "params": {"name": "lua_validate", "arguments": {"path": f}}})
    mid += 1
msgs.append({"jsonrpc": "2.0", "id": 99, "method": "tools/call",
             "params": {"name": "engine_info", "arguments": {}}})

p = subprocess.run([sys.executable, "tools/gobrew_mcp.py"],
                   input="\n".join(json.dumps(m) for m in msgs),
                   capture_output=True, text=True, timeout=120, cwd=str(ROOT))

for line in p.stdout.splitlines():
    r = json.loads(line)
    if r.get("id") == 2:
        tools = r["result"]["tools"]
        print(f"TOOLS ({len(tools)}):", ", ".join(t["name"] for t in tools))
    else:
        res = r.get("result", r.get("error"))
        txt = res["content"][0]["text"] if isinstance(res, dict) and "content" in res else res
        first = str(txt).splitlines()[0] if txt else ""
        print(f"id={r.get('id')}: {first[:170]}")
if p.stderr.strip():
    print("STDERR:", p.stderr[:400])
