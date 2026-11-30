"""运行期目录：崩溃日志放在用户级数据目录下。

Windows: %LOCALAPPDATA%\\ImageViewer
macOS:   ~/Library/Application Support/ImageViewer
其它:    $XDG_DATA_HOME/ImageViewer 或 ~/.local/share/ImageViewer
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIR_NAME = "ImageViewer"


def app_dir() -> Path:
    """用户级数据根目录；环境变量 `IMAGEVIEWER_HOME` 可整体覆盖（测试/便携用）。"""
    override = os.environ.get("IMAGEVIEWER_HOME")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")
    return Path(base) / APP_DIR_NAME


def log_dir() -> Path:
    return app_dir() / "logs"


def ensure(path: Path) -> Path:
    """建目录（已存在则忽略）；返回同一个 Path 便于链式调用。"""
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path
