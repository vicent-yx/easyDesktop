#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""启动期初始化：标准流 UTF-8、打包后日志重定向（含 10MB 轮转）或静默丢弃。

- setup()：主程序用，打包后把 print 与未捕获异常写入日志。
- setup_quiet()：安装器等无需日志的程序用，打包后把 print/stderr 丢弃到 devnull。
直接运行源码时两者都只修正标准流编码，不重定向输出。
"""

import os
import sys
import threading
import time
import traceback


class _RotatingLog:
    """按大小轮转的日志写入器：超过上限时转存为 .log.1（覆盖旧备份）。"""

    MAX_BYTES = 10 * 1024 * 1024

    def __init__(self, path):
        self.path = path
        self.encoding = "utf-8"
        self.errors = "replace"
        self._lock = threading.Lock()
        self._file = open(path, "a", encoding=self.encoding, buffering=1)

    def _rotate(self):
        self._file.flush()
        self._file.close()
        backup = self.path + ".1"
        try:
            if os.path.exists(backup):
                os.remove(backup)
            os.replace(self.path, backup)
        except OSError:
            pass
        self._file = open(self.path, "a", encoding=self.encoding, buffering=1)

    def write(self, text):
        if not isinstance(text, str):
            text = str(text)
        with self._lock:
            try:
                size = os.path.getsize(self.path)
                need = len(text.encode(self.encoding, "replace"))
                if size + need > self.MAX_BYTES:
                    self._rotate()
            except OSError:
                pass
            return self._file.write(text)

    def flush(self):
        with self._lock:
            return self._file.flush()

    def isatty(self):
        return False


def _setup_frozen_logging():
    """仅在 PyInstaller 打包后的窗口模式下，把 print 与未捕获异常写入日志文件。"""
    if not getattr(sys, "frozen", False):
        return

    try:
        log_path = os.path.join(os.path.dirname(sys.executable), "easyDesktop.log")
        log = _RotatingLog(log_path)
    except OSError:
        fallback_dir = os.environ.get("LOCALAPPDATA") or os.environ.get("TEMP")
        if not fallback_dir:
            return
        app_dir = os.path.join(fallback_dir, "easyDesktop")
        os.makedirs(app_dir, exist_ok=True)
        log = _RotatingLog(os.path.join(app_dir, "easyDesktop.log"))

    sys.stdout = log
    sys.stderr = log
    log.write("\n===== %s =====\n" % time.strftime("%Y-%m-%d %H:%M:%S"))

    def _hook(exc_type, exc_value, exc_tb):
        log.write("".join(traceback.format_exception(exc_type, exc_value, exc_tb)))
        log.flush()

    sys.excepthook = _hook


def _reconfigure_streams():
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def setup():
    """在所有业务代码之前调用：修正标准流编码，并在打包环境下接入日志。"""
    _reconfigure_streams()
    _setup_frozen_logging()


def setup_quiet():
    """修正标准流编码；打包后把 print/stderr 丢弃到 devnull，不写日志。"""
    _reconfigure_streams()
    if getattr(sys, "frozen", False):
        devnull = open(os.devnull, "w", encoding="utf-8")
        sys.stdout = devnull
        sys.stderr = devnull
