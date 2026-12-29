# GoBrew

**Крошечный Lua-движок для PSP Go (OneLua v4) с MCP-мостом для ИИ-агентов.**

Писался под конкретную задачу: переносить маленькие инди-игры с ПК на
PSP Go и при этом давать ИИ-агенту (OpenCode/Claude/любой MCP-клиент)
возможность **самому** править код, заливать его на консоль по WiFi,
делать скриншоты и перезапускать игру — в цикле «правка → проверка».

```
OpenCode ──MCP──► gobrew_mcp.py ──WiFi/TCP──► agent.lua на PSP ──► движок/игра
```

## Что внутри

| Слой | Файлы | Что умеет |
|---|---|---|
| **Ядро** | `psp/engine/*` | цикл с dt, сцены+стек, ввод, камера, спрайты, тайлмапы, AABB-физика, звук, ассеты, лог, recovery при краше |
| **2D** | `engine/gfx,tilemap,sprite,physics2d` | 480x272, процедурные заглушки (игра работает вообще без ассетов) |
| **3D** | `engine/engine3d.lua` | нативный amg OneLua: OBJ-модели, камеры, свет, туман, физика, хайтмапы |
| **Мост** | `psp/bridge/agent.lua` | TCP-сервер на PSP, 1 команда/кадр, EVAL/PUSH/PULL/SHOT/LOGS/RELOAD, живёт даже в crash-экране |
| **PC-инструменты** | `tools/*` | MCP-сервер (чистый stdlib), CLI-клиент моста, конвертер арта, генератор демо-ассетов |
| **Демо-игра** | `psp/game/*` | меню, 2D-платформер с монетками, 3D-сцена с кубом |

## Быстрый старт

1. **PSP Go**: OneLua v4 + папка с `psp/*` (см. `docs/INSTALL.md`)
2. **ПК**: `python tools/make_assets.py` (сгенерит звук+спрайты)
3. Запусти игру на PSP, в меню внизу увидишь `bridge: listening @IP`
4. Впиши IP в `gobrew.json`
5. `python tools/gobrew_bridge.py ping` — должно ответить
6. Для MCP: открой проект в OpenCode (`opencode.json` уже настроен)

## Релизы: exe / AppImage (без питона на борту)

Готовые сборки лежат в [Releases](https://github.com/timkerton7-byte/gobrew/releases),
собирает GitHub Actions по тегу `v*`:

| Файл | Что это |
|---|---|
| `GoBrew-<ver>-windows-x64.zip` | `gobrew.exe` + `gobrew.json` + `psp/` + `docs/` — распаковать и работать |
| `GoBrew-<ver>-linux-x86_64.AppImage` | самодостаточный AppImage (chmod +x и запуск) |

Один бинарник = всё: MCP-сервер (для агентов) + CLI моста + конвертер арта
+ генератор ассетов + **Workbench UI**:

```
двойной клик по gobrew.exe  ->  Workbench UI (для себя)
gobrew.exe ping                        ./GoBrew-*.AppImage ping
gobrew.exe shot out.png                ./GoBrew-*.AppImage shot out.png
gobrew.exe deploy                      ./GoBrew-*.AppImage deploy
gobrew.exe convert art/hero.png        ./GoBrew-*.AppImage convert art/hero.png
gobrew.exe assets                      ./GoBrew-*.AppImage assets
gobrew.exe mcp                         MCP-сервер (для агентов, или просто пайпы)
```

## GoBrew Studio (UI)

`gobrew ui` (или двойной клик по exe) открывает **GoBrew Studio** — редактор
движка на Qt в духе Godot: тёмная тема, докируемые панели, живой вьюпорт.

```
┌ Project ─┐  ┌────────── Viewport (live PSP) ──────┐  ┌ Scenes ─┐
│ дерево    │  │  скриншот экрана консоли 1.5s       │  │ список  │
│ файлов    │  └─────────────────────────────────────┘  │ кнопки  │
│ psp/      │  ┌ Code Editor (Lua, Save+Push) ──────┐  └─ Assets ┘
└───────────┘  ┌────────── Console (лог + eval) ─────┐
               └──────────────────────────────────────┘
```

| Панель | Что делает |
|---|---|
| **Viewport** | живой экран PSP (auto 1.5s), Grab, Save as... — твой «превью игры» |
| **Project** | дерево `psp/`, двойной клик — открыть файл в редакторе |
| **Scenes** | сцены `psp/game/*.lua`: New (шаблон 2D/3D), Push, Push+Reload, **Switch on device** |
| **Code Editor** | Lua: Save / Save+Push / Save+Push+Reload |
| **Assets** | список ассетов с превью + Convert PC image (лимит 512x512) |
| **Console** | лог движка + строка `eval>` — Lua выполняется прямо в работающей игре |

Тулбар: Ping / Deploy psp/ / Reload / Screenshot + host/port.
Все панели перетаскиваются и закрываются (View). Без PySide6 доступен
простой Tk-фоллбэк (`gobrew ui` попробует Studio первым).

MCP для OpenCode с бинариком:

```jsonc
{
  "mcp": { "servers": { "gobrew": {
    "type": "local",
    "command": ["C:/tools/gobrew/gobrew.exe"]   // или путь к .AppImage
  } } }
}
```

`gobrew.json` кладётся рядом с бинарником (в AppImage — внутри, рядом с
данными). Замечание: SmartScreen может ворчать на неподписанный exe —
«Выполнить в любом случае».

## Документация

- `docs/INSTALL.md` — установка на PSP Go / PPSSPP, WiFi, траблшутинг
- `docs/ENGINE.md` — API движка + шпаргалка OneLua (агентам отдавать первым)
- `docs/AGENT.md` — MCP, протокол моста, цикл работы агента
- `docs/PORTING.md` — как переносить инди-игры с ПК

## Кнопки (демо)

X — прыжок/выбор · O — назад · SQUARE — стиль рендера (3D) ·
SELECT — отладка · L+R+START — выход

## Статус / ограничения

- v0.1.0: ядро готово, демо играбельно. Баги OneLua-сокетов на разных
  CFW возможны (есть kill-switch `bridge.enabled=false`)
- 3D — обёртка над amg: возможности богатые (физика, тени), но сложные
  сцены тянет слабо — PSP всё-таки 2004 год
- PNG ≤ 512x512 (лимит OneLua), RAM 64 МБ
