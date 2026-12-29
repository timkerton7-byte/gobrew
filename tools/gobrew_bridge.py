#!/usr/bin/env python3
"""
GOBREW :: tools/gobrew_bridge.py
PC-клиент моста агентов. Подключается к TCP-серверу на PSP (OneLua),
одна команда = одно соединение (one-shot protocol).

Используется MCP-сервером (gobrew_mcp.py) и как CLI:
  python tools/gobrew_bridge.py ping
  python tools/gobrew_bridge.py logs [n]
  python tools/gobrew_bridge.py eval "1+1"
  python tools/gobrew_bridge.py push <local> [remote]
  python tools/gobrew_bridge.py pull <remote> [local]
  python tools/gobrew_bridge.py shot [out.png]
  python tools/gobrew_bridge.py list [dir]
  python tools/gobrew_bridge.py reload
  python tools/gobrew_bridge.py deploy
"""
from __future__ import annotations

import json
import os
import pathlib
import socket
import sys

from gobrew_common import app_root


def load_config() -> dict:
    cfg_path = app_root() / "gobrew.json"
    cfg = {"psp": {"host": "192.168.1.77", "port": 7777, "timeout": 8}}
    if cfg_path.exists():
        try:
            cfg.update(json.loads(cfg_path.read_text(encoding="utf-8")))
        except Exception as e:  # noqa: BLE001
            print(f"[gobrew] config read error: {e}", file=sys.stderr)
    if os.environ.get("GOBREW_PSP_HOST"):
        cfg["psp"]["host"] = os.environ["GOBREW_PSP_HOST"]
    if os.environ.get("GOBREW_PSP_PORT"):
        cfg["psp"]["port"] = int(os.environ["GOBREW_PSP_PORT"])
    return cfg


class BridgeError(Exception):
    pass


class GobrewBridge:
    def __init__(self, host: str | None = None, port: int | None = None, timeout: float | None = None):
        cfg = load_config()["psp"]
        self.host = host or cfg["host"]
        self.port = int(port or cfg.get("port", 7777))
        self.timeout = float(timeout or cfg.get("timeout", 8))

    # ------------------------------------------------------------- link
    def _connect(self) -> socket.socket:
        try:
            s = socket.create_connection((self.host, self.port), timeout=self.timeout)
        except OSError as e:
            raise BridgeError(
                f"cannot connect to {self.host}:{self.port} ({e}). "
                "Is the game running on PSP with WiFi connected and bridge enabled?"
            ) from e
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        return s

    @staticmethod
    def _recvline(f) -> str:
        line = f.readline()
        if not line:
            raise BridgeError("connection closed by PSP before reply")
        return line.decode("utf-8", "replace").rstrip("\r\n")

    def request(self, cmd: str, arg: str = "", payload: bytes | None = None):
        """Возвращает (text, bytes). text — пояснение, bytes — бинарные данные."""
        with self._connect() as s:
            f = s.makefile("rb")
            header = f"{cmd} {arg}".strip()
            if payload is not None:
                s.sendall(f"{header} {len(payload)}\n".encode())
                if payload:
                    s.sendall(payload)
            else:
                s.sendall(f"{header}\n".encode())
            try:
                resp = self._recvline(f)
                if resp.startswith("ERR"):
                    raise BridgeError(resp[4:].strip() or "PSP returned error")
                parts = resp.split(" ", 2)
                # длина = следующий токен-число после OK/RET
                if len(parts) >= 2 and parts[0] in ("OK", "RET") and parts[1].isdigit():
                    n = int(parts[1])
                    data = b""
                    while len(data) < n:
                        chunk = s.recv(min(65536, n - len(data)))
                        if not chunk:
                            break
                        data += chunk
                    text = parts[2] if len(parts) > 2 else ""
                    return text, data
            except (socket.timeout, TimeoutError) as e:
                raise BridgeError(
                    f"timeout waiting for reply from {self.host}:{self.port}. "
                    "Is the game running on PSP with WiFi connected and bridge enabled?"
                ) from e
            except OSError as e:
                raise BridgeError(f"connection error while talking to PSP: {e}") from e
            text = resp[3:] if resp.startswith("OK ") else resp
            return text, b""
            text = resp[3:] if resp.startswith("OK ") else resp
            return text, b""

    # ------------------------------------------------------- operations
    def ping(self) -> str:
        text, _ = self.request("PING")
        return text

    def logs(self, n: int = 60) -> str:
        _, data = self.request("LOGS", str(n))
        return data.decode("utf-8", "replace")

    def eval(self, code: str) -> str:
        _, data = self.request("EVAL", payload=code.encode("utf-8"))
        return data.decode("utf-8", "replace")

    def push(self, remote_path: str, data: bytes) -> str:
        text, _ = self.request("PUSH", remote_path, payload=data)
        return text

    def pull(self, remote_path: str) -> bytes:
        _, data = self.request("PULL", remote_path)
        return data

    def list_dir(self, dir_: str = "") -> str:
        _, data = self.request("LIST", dir_)
        return data.decode("utf-8", "replace")

    def screenshot(self) -> bytes:
        _, data = self.request("SHOT")
        return data

    def reload(self) -> str:
        text, _ = self.request("RELOAD")
        return text

    def deploy(self, src_dir: pathlib.Path | None = None, remote_prefix: str = "") -> list[str]:
        """Залить все файлы из psp/ на PSP. Возвращает список строк-результатов."""
        src = src_dir or (app_root() / "psp")
        results = []
        for p in sorted(src.rglob("*")):
            if not p.is_file() or p.name == "tmp_shot.png":
                continue
            rel = p.relative_to(src).as_posix()
            remote = remote_prefix + rel
            self.push(remote, p.read_bytes())
            results.append(f"{rel} ({p.stat().st_size} bytes)")
        return results


# ----------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print(__doc__)
        return 1
    cmd = argv[0].lower()
    br = GobrewBridge()
    try:
        if cmd == "ping":
            print(br.ping())
        elif cmd == "logs":
            print(br.logs(int(argv[1]) if len(argv) > 1 else 60))
        elif cmd == "eval":
            print(br.eval(argv[1] if len(argv) > 1 else "1+1"))
        elif cmd == "push":
            local = pathlib.Path(argv[1])
            remote = argv[2] if len(argv) > 2 else local.name
            print(br.push(remote, local.read_bytes()))
        elif cmd == "pull":
            remote = argv[1]
            data = br.pull(remote)
            local = pathlib.Path(argv[2]) if len(argv) > 2 else pathlib.Path(pathlib.Path(remote).name)
            local.write_bytes(data)
            print(f"saved {local} ({len(data)} bytes)")
        elif cmd == "shot":
            data = br.screenshot()
            out = pathlib.Path(argv[1]) if len(argv) > 1 else app_root() / "last_shot.png"
            out.write_bytes(data)
            print(f"saved {out} ({len(data)} bytes)")
        elif cmd == "list":
            print(br.list_dir(argv[1] if len(argv) > 1 else ""))
        elif cmd == "reload":
            print(br.reload())
        elif cmd == "deploy":
            done = br.deploy()
            print(f"pushed {len(done)} files:\n  " + "\n  ".join(done))
        else:
            print(f"unknown command: {cmd}")
            return 1
    except BridgeError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
