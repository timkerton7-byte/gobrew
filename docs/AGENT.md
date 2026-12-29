# GoBrew для ИИ-агентов (MCP)

## Схема

```
┌──────────┐  MCP (stdio)   ┌──────────────────┐   WiFi/TCP 7777   ┌─────────┐
│ OpenCode │ ◄────────────► │ tools/gobrew_mcp.py│ ◄──────────────► │ PSP Go  │
│  агент   │                │  + gobrew_bridge   │  one-shot cmds   │ OneLua  │
└──────────┘                └──────────────────┘                  └─────────┘
```

PSP-сторона: `psp/bridge/agent.lua` — TCP-сервер, обрабатывает максимум
одну команду за кадр, поэтому игра не фризится. Одна команда = одно
соединение.

## Подключение к OpenCode

Файл `opencode.json` уже лежит в корне проекта:

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "gobrew": { "type": "local", "command": ["python", "tools/gobrew_mcp.py"], "cwd": "." }
    }
  }
}
```

**Вариант с готовым бинариком** (из Releases, без питона):

```jsonc
{
  "mcp": {
    "servers": {
      "gobrew": {
        "type": "local",
        "command": ["C:/tools/gobrew/gobrew.exe"]   // или путь к .AppImage
      }
    }
  }
}
```

Бинарник без аргументов = MCP-сервер; с аргументами (`ping`, `shot`,
`deploy`, `convert`...) = CLI моста. `gobrew.json` рядом с ним.

Открой папку проекта в OpenCode — сервер подхватится сам
(`opencode mcp list` покажет `gobrew connected`).

IP PSP задаётся в `gobrew.json` (`psp.host`) или переменной окружения
`GOBREW_PSP_HOST`.

## Инструменты (префикс `gobrew_`)

### Проект
| Инструмент | Что делает |
|---|---|
| `engine_info` | обзор проекта + рабочий процесс |
| `engine_api` | **весь API движка и OneLua** (docs/ENGINE.md) — читать перед кодом |
| `project_list` / `project_read` / `project_write` | файлы проекта (сандбокс: только корень) |
| `lua_validate` | синтакс-чек Lua (luac, если есть; иначе эвристика) |
| `scene_scaffold` | сгенерировать сцену `game/<name>.lua` (2d/3d) |
| `tilemap_from_csv` | CSV/TSV сетка -> LEVEL-строки для тайлмапы |
| `asset_convert` | арт с ПК -> PNG ≤512x512 для PSP (Pillow) |

### Живая PSP
| Инструмент | Что делает |
|---|---|
| `psp_status` | ping: сцена, fps, ram, ip, режим |
| `psp_logs` | хвост лога движка |
| `psp_eval` | выполнить Lua **внутри работающей игры**, вернуть результат |
| `psp_push` | залить файл `psp/<path>` на PSP (`reload: true` — перезапуск) |
| `psp_pull` | прочитать файл с PSP |
| `psp_screenshot` | PNG скриншота экрана PSP (отдаётся картинкой агенту) |
| `psp_reload` | перезапуск хоумбрю (подхват изменений движка/конфига) |
| `psp_deploy` | залить весь `psp/` и перезапустить |

## Рабочий цикл агента

```
engine_api → project_read (сцена) → правки → lua_validate
→ psp_push("game/play2d.lua") → psp_screenshot → psp_logs
```

- Изменения в `game/*.lua`: `psp_push` + `psp_eval("GB.scenes.reload?...")`…
  проще всего: push файла и `psp_eval("GB.scenes.switch('play2d')")`
  заново не перечитает файл — для полного применения нужен
  `psp_reload` (перезапуск хоумбрю, ~3 сек) **или** точечный
  `psp_eval('dofile("...path.../game/x.lua")')` + повторный switch.
- Изменения в `engine/`, `config.lua`, ассеты: всегда `psp_reload`
- Проверка гипотез на живую: `psp_eval("return GB.scenes.name()")`

## Протокол моста (для отладки/CLI)

Заголовок ASCII + `\n`, затем опционально payload (длина в заголовке):

```
PING                    -> OK <status>
LOGS <n>                -> OK <len>\n<log tail>
EVAL <len>\n<code>      -> RET <len>\n<result>
PUSH <path> <len>\n<..> -> OK saved <path> <n>
PULL <path>             -> OK <len>\n<bytes>
LIST <dir>              -> OK <len>\n<listing>
SHOT                    -> OK <len>\n<png>
RELOAD                  -> OK restarting (+ os.restart())
EXIT                    -> OK bye
ошибки:                 -> ERR <message>
```

Пути относительные корню приложения, `..` запрещён.

CLI без MCP: `python tools/gobrew_bridge.py ping|shot|eval "..."|push|pull|deploy`.

## Recovery-режим

Если Lua-код упал фатально, движок рисует красный crash-экран, но мост
продолжает работать (poll в recovery-цикле). Значит агент может:
1. `psp_logs` — увидеть traceback
2. `project_write` + `lua_validate` исправление
3. `psp_push` + `psp_reload` — игра перезапустится уже исправной
