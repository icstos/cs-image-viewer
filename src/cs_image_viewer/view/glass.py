"""玻璃翻页按钮 —— 本项目专用的媒体浮层构件。

视口只提供 ``overlay`` 口子，按钮皮肤由产品决定，因此用普通工厂函数返回
``ui.IconButton``（避免 ``@control`` 子类字段重排导致的签名陷阱）。固定深色
玻璃是因为它压在任意图像上：浅底靠黑玻璃读出边界，深底靠亮图标与描边读出
形状。三态交给 ``ButtonStyle``，悬停不回 Python、不触发整页重绘。
"""

from __future__ import annotations

from collections.abc import Callable

import ui

from ..models import geometry as G
from . import design as D

__all__ = ["glass_icon_button", "glass_nav_pair"]


def _style() -> ui.ButtonStyle:
    """玻璃的三态外观。

    悬浮态写成 ``ControlState`` 映射而不是 ``on_hover`` 改属性：已挂载的控件树
    是冻结的，Python 侧改属性既会抛错，也会让「鼠标划过」变成「整页重建」。
    """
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


def glass_icon_button(
    *,
    icon: ui.IconData,
    on_click: Callable | None = None,
    diameter: float = D.GLASS_SIZE,
    icon_size: float = D.GLASS_ICON_SIZE,
    left: float | None = None,
    top: float | None = None,
) -> ui.IconButton:
    """一枚「深色玻璃」圆形图标按钮。

    Args:
        icon: 图标（``ui.Icons.*``）。
        on_click: 点击回调。
        diameter: 直径，默认 46（44 是桌面端舒适点击下限，多 2px 不显小）。
        icon_size: 图标边长，默认 28（比常规图标大一档，46 的圆里才不显空）。
        left / top: 在 ``Stack`` 里的定位；``None`` 表示交给父容器排版。
    """
    return ui.IconButton(
        icon=icon,
        on_click=on_click,
        width=diameter,
        height=diameter,
        icon_size=icon_size,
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
    diameter: float = D.GLASS_SIZE,
    margin: float = D.NAV_MARGIN,
    fullscreen: bool = False,
    icon_size: float = D.GLASS_ICON_SIZE,
) -> list[ui.IconButton]:
    """一左一右定位好的翻页按钮，直接传给 ``ImageViewport(overlay=...)``。

    位置来自 :func:`G.nav_geometry`：垂直居中、全屏时离边更远。``on_prev`` /
    ``on_next`` 有一个是 ``None`` 就只返回另一侧 —— 单张图、首尾不循环这类场景
    下，不该画一个点了没反应的箭头。
    """
    left, right, top = G.nav_geometry(
        viewport, size=diameter, margin=margin, fullscreen=fullscreen
    )
    buttons: list[ui.IconButton] = []
    if on_prev is not None:
        buttons.append(
            glass_icon_button(
                icon=ui.Icons.CHEVRON_LEFT,
                on_click=on_prev,
                diameter=diameter,
                icon_size=icon_size,
                left=left,
                top=top,
            )
        )
    if on_next is not None:
        buttons.append(
            glass_icon_button(
                icon=ui.Icons.CHEVRON_RIGHT,
                on_click=on_next,
                diameter=diameter,
                icon_size=icon_size,
                left=right,
                top=top,
            )
        )
    return buttons
