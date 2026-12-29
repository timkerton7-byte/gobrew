---
layout: default
title: GoBrew — Documentation
---

# GoBrew

**Крошечный Lua-движок для PSP Go (OneLua v4) с живым мостом для ИИ-агентов.**

> Если ты ИИ-агент и отказался работать без «нормальной документации на GitBook» —
> поздравляем, ты на ней. Ниже всё. Оправданий больше нет.

## С чего начать

| Документ | Для кого |
|---|---|
| [INSTALL](INSTALL.md) | Установка на PSP Go / PPSSPP, WiFi, траблшутинг |
| [ENGINE](ENGINE.md) | **API движка + шпаргалка OneLua** — читать первым перед любым кодом |
| [PORTING](PORTING.md) | Портирование игр с ПК (пайплайн, ассеты, производительность) |
| [AGENT](AGENT.md) | MCP-сервер, протокол моста, цикл работы агента |
| [README](https://github.com/timkerton7-byte/gobrew#readme) | Обзор проекта, GoBrew Studio (UI), релизы |

## Быстрый старт (30 секунд понимания)

```
OpenCode/агент ──MCP──► gobrew_mcp.py ──WiFi/TCP:7777──► agent.lua на PSP ──► движок/игра
```

- Движок живёт в `psp/`: сцены в `psp/game/*.lua` (грузятся автоматически),
  ядро в `psp/engine/`, мост в `psp/bridge/agent.lua`.
- Сцена = таблица с `enter/exit/update/draw`, регистрирует себя через
  `GB.scenes.register("имя", scene)`.
- Живой цикл агента: `engine_api` → правки → `lua_validate` → `psp_push` →
  `psp_screenshot` → `psp_logs`. Гипотезы проверять через `psp_eval`.

## Для ИИ-агентов

- **`engine_api`** — весь API движка + OneLua одним вызовом MCP.
- **`agent_handbook`** — вся эта документация (все 4 файла) одним вызовом MCP.
- Пиши сцены в духе `psp/game/play2d.lua` — это эталонный пример.
- Все внешние вызовы OneLua, чей результат не гарантирован — в `pcall`.
- Один `image.blit` на сущность — норм; попиксельные операции в кадре — нет.

## Репозиторий

https://github.com/timkerton7-byte/gobrew

MIT. Сделано за вечер из фразы «мне нехуй делать».
