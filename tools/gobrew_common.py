#!/usr/bin/env python3
"""
GOBREW :: tools/gobrew_common.py
Общая утилита: корень проекта для dev-режима (python-скрипты) и для
frozen-режима (PyInstaller exe / AppImage). В frozen-режиме ищем
gobrew.json рядом с бинарником или в стандартных местах бандла.
"""
import pathlib
import sys


def app_root() -> pathlib.Path:
    if getattr(sys, "frozen", False):
        exe_dir = pathlib.Path(sys.executable).resolve().parent
        candidates = [
            exe_dir,                                # zip-бандл: exe + gobrew.json рядом
            exe_dir.parent,                         # на всякий случай
            exe_dir / "share" / "gobrew",           # AppImage: usr/bin -> usr/share/gobrew
        ]
        for c in candidates:
            if (c / "gobrew.json").exists():
                return c
        return exe_dir
    # dev: этот файл лежит в tools/
    return pathlib.Path(__file__).resolve().parent.parent
