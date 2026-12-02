"""仓库根路径的唯一出口。

开发态与打包态的目录层级一致：本文件位于 ``<root>/src/cs_image_viewer/``，
``parents[2]`` 始终是应用根。不要在调用处按 ``__file__`` 自己数层级。
"""

from __future__ import annotations

from pathlib import Path


def repo_root() -> Path:
    """仓库根（开发态）/ 应用根（打包态，main.py 所在目录）。"""
    return Path(__file__).resolve().parents[2]
