"""显示数据来源 —— 本进程内的本地解码器。

它实现 ``service.ports.DisplayProvider``，因此 ``service`` 层完全不知道
解码用的具体技术；换实现只需要改 ``main.py`` 的一行装配。
"""

from __future__ import annotations

from .local import LocalDisplay

__all__ = ["LocalDisplay"]
