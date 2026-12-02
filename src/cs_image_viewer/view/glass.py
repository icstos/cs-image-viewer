"""玻璃翻页按钮 —— 压在任意图像上的半透明圆形浮层。

视口只提供 ``overlay`` 口子，皮肤由本项目决定：固定深色玻璃，浅底靠黑玻璃读出
边界，深底靠亮图标与描边读出形状。三态交给 ``ButtonStyle``，悬停不回 Python。
用普通工厂函数而非 ``@control`` 子类，避免子类字段重排导致的签名陷阱。
"""

from __future__ import annotations

from collections.abc import Callable

import ui

from ..models import geometry as G
from . import design as D

__all__ = ["glass_nav_pair"]


def _style() -> ui.ButtonStyle:
    """玻璃的三态外观；悬停交给渲染端，不触发整页重绘。"""
    return ui.ButtonStyle(
        shape=ui.CircleBorder(),
        padding=0,
        animation_duration=ui.DURATION["fast"],
        bgcolor={
            ui.ControlState.DEFAULT: D.C_GLASS,
            ui.ControlState.HOVERED: D.C_GLASS_ACTIVE,
            ui.ControlState.DISABLED: D.C_GLASS,
        },
        icon_color={
            ui.ControlState.DEFAULT: D.C_GLASS_ICON,
            ui.ControlState.HOVERED: D.C_GLASS_ICON_ACTIVE,
            ui.ControlState.DISABLED: ui.Colors.with_opacity(0.38, D.C_GLASS_ICON),
        },
        overlay_color=D.C_GLASS_OVERLAY,
        side=ui.BorderSide(1, D.C_GLASS_EDGE),
        elevation={
            ui.ControlState.DEFAULT: 2,
            ui.ControlState.HOVERED: 6,
        },
        shadow_color=D.C_GLASS_SHADOW,
    )


def _button(icon: ui.IconData, on_click: Callable, left: float, top: float) -> ui.IconButton:
    return ui.IconButton(
        icon=icon,
        on_click=on_click,
        width=D.GLASS_SIZE,
        height=D.GLASS_SIZE,
        icon_size=D.GLASS_ICON_SIZE,
        left=left,
        top=top,
        mouse_cursor=ui.MouseCursor.CLICK,
        style=_style(),
    )


def glass_nav_pair(
    *,
    viewport: G.ViewSize,
    on_prev: Callable | None = None,
    on_next: Callable | None = None,
    fullscreen: bool = False,
) -> list[ui.IconButton]:
    """一左一右定位好的翻页按钮，直接传给 ``ImageViewport(overlay=...)``。

    位置来自 :func:`G.nav_geometry`：垂直居中、全屏时离边更远。回调为 ``None``
    就不画那一侧 —— 单张图时不该出现点了没反应的箭头。
    """
    left, right, top = G.nav_geometry(
        viewport, size=D.GLASS_SIZE, margin=D.NAV_MARGIN, fullscreen=fullscreen
    )
    buttons: list[ui.IconButton] = []
    if on_prev is not None:
        buttons.append(_button(ui.Icons.CHEVRON_LEFT, on_prev, left, top))
    if on_next is not None:
        buttons.append(_button(ui.Icons.CHEVRON_RIGHT, on_next, right, top))
    return buttons
