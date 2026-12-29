#!/usr/bin/env python3
"""
GOBREW :: tools/gobrew.py
Единая точка входа PC-инструментов (собирается в exe/AppImage):

  gobrew mcp                  MCP-сервер для OpenCode (по умолчанию без аргументов)
  gobrew ping|logs|eval|push|pull|list|shot|reload|deploy   мост к PSP
  gobrew convert <src> [out] [--max N] [--scale F]          арт с ПК -> PNG для PSP
  gobrew assets               сгенерировать демо-ассеты в psp/assets/
  gobrew version              версия
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

USAGE = """GoBrew - PC tools for the tiny PSP Go Lua engine

usage:
  gobrew [mcp]                       MCP server when run by an MCP client (piped stdio);
                                     double-click / interactive start opens the UI
  gobrew ui                          GoBrew Studio (Qt UI, dockable panels)
  gobrew ping                        check the bridge on PSP
  gobrew logs [n]                    engine log tail
  gobrew eval "<lua code>"           run Lua inside the running game
  gobrew push <local> [remote]       send a file to PSP
  gobrew pull <remote> [local]       read a file from PSP
  gobrew shot [out.png]              grab a screenshot
  gobrew list [dir]                  list files on PSP
  gobrew reload                      restart the homebrew on PSP
  gobrew deploy                      push the whole psp/ folder + reload
  gobrew convert <src> [out] [--max N] [--scale F]   PC art -> PSP PNG
  gobrew assets                      (re)generate demo assets into psp/assets/
  gobrew version                     print version

config: gobrew.json next to the binary (psp.host / psp.port), or env
GOBREW_PSP_HOST / GOBREW_PSP_PORT.
"""


def _version() -> str:
    import gobrew_mcp  # noqa: PLC0415
    return gobrew_mcp.VERSION


def main() -> int:
    argv = sys.argv[1:]
    if argv:
        cmd = argv[0]
    else:
        # Без аргументов: запущено человеком (TTY) -> Workbench UI,
        # из MCP-клиента (stdin/stdout — пайпы) -> MCP-сервер.
        try:
            interactive = sys.stdin.isatty() and sys.stdout.isatty()
        except Exception:  # noqa: BLE001
            interactive = False
        cmd = "ui" if interactive else "mcp"

    if cmd in ("--help", "-h", "help"):
        print(USAGE)
        return 0

    if cmd == "version":
        print(f"gobrew {_version()}")
        return 0

    if cmd == "mcp":
        import gobrew_mcp  # noqa: PLC0415
        return gobrew_mcp.main()

    if cmd == "ui" or cmd == "studio":
        try:
            import gobrew_studio  # noqa: PLC0415
            return gobrew_studio.main()
        except ImportError:
            # нет PySide6 — старый Tk-Workbench
            import gobrew_ui  # noqa: PLC0415
            return gobrew_ui.main()

    if cmd == "assets":
        import make_assets  # noqa: PLC0415
        return make_assets.main()

    if cmd == "convert":
        import convert_assets  # noqa: PLC0415
        sys.argv = [sys.argv[0]] + argv[1:]
        return convert_assets.main()

    # остальное — глаголы моста к PSP
    import gobrew_bridge  # noqa: PLC0415
    sys.argv = [sys.argv[0]] + argv
    return gobrew_bridge.main()


if __name__ == "__main__":
    raise SystemExit(main())
