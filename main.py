"""ImageViewer —— 桌面端轻量看图软件（基于 cs-ui 声明式 UI）。

运行::

    py -3.12 main.py                 # 空窗口
    py -3.12 main.py <图片或文件夹>    # 直接打开

本文件是**唯一的组合根**：它认识所有具体实现，因此其它文件都不必互相认识。
装配顺序即依赖方向::

    infra   →   service   →   viewmodel   →   view
    （PIL / 回收站 / 注册表）  （画册用例）    （界面状态）    （控件树）

启动顺序「先布置后显示」：

1. 窗口以隐藏状态创建（开发模式 ``FLET_APP_HIDDEN``，打包版由
   ``[tool.flet.app] hide_window_on_start`` 控制）；
2. Python 侧构建完 UI 树后，一次性下发尺寸 / 主题 / 底色；
3. 窗口仍在隐藏状态下居中，并把标题栏切成深色；
4. 最后一步才显示窗口 —— 用户第一眼看到的就是渲染完成的界面。

调试环境变量：``CSIV_TIMING=1`` 打印阶段耗时，``CSIV_SMOKE=1`` 自动退出，
``CSIV_WEB=1`` 以 Web 方式启动。
"""

from __future__ import annotations

import asyncio
import os
import sys
import time
from pathlib import Path

# src 布局必需：隔离打包环境（flet build / PyInstaller 等）不会执行 pip install -e .，
# 包被编译到 <app>/src/cs_image_viewer/，而运行时 sys.path 只有 <app>/ 根、不含 src。
# 这段同时覆盖开发态与打包态；删掉即打包后 ModuleNotFoundError。
_ROOT = Path(__file__).resolve().parent
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path and (_SRC / "cs_image_viewer").is_dir():
    sys.path.insert(0, str(_SRC))

import ui

from cs_image_viewer.infra import paths
from cs_image_viewer.infra.association import WindowsAssociation
from cs_image_viewer.infra.concurrency import AsyncioRunner
from cs_image_viewer.infra.display import LocalDisplay
from cs_image_viewer.infra.platform import SystemPlatform, ctrl_pressed
from cs_image_viewer.infra.trash import TrashBin
from cs_image_viewer.infra.windows import (
    apply_dark_title_bar,
    ensure_visible,
    start_show_watchdog,
)
from cs_image_viewer.service import ViewerService
from cs_image_viewer.view import build_app, design, remember_window_size
from cs_image_viewer.view.scheduler import PageTaskScheduler
from cs_image_viewer.viewmodel import ViewerViewModel

# 文件关联启动器写入的通道（与 infra/association.py 保持一致）
OPEN_ENV = "IMAGEVIEWER_OPEN"

WINDOW_WIDTH = 1100
WINDOW_HEIGHT = 760
WINDOW_MIN_WIDTH = 640
WINDOW_MIN_HEIGHT = 480
WINDOW_TITLE = "ImageViewer"

# 窗口底色取色表的 surface：与 page.bgcolor、主题下发的画布色同族，
# 隐藏窗口期间的漏画帧也不会闪出白色。
BG_COLOR = design.C_SURFACE

# 启动计时起点（模块导入即开始，覆盖 Python 端全部启动开销）
_T0 = time.perf_counter()
_TIMING = bool(os.environ.get("CSIV_TIMING"))


def _mark(label: str) -> None:
    """打印启动阶段耗时（仅 CSIV_TIMING 开启时输出，正常启动零开销）。"""
    if _TIMING:
        print(f"[boot] {label} +{(time.perf_counter() - _T0) * 1000:.0f}ms", flush=True)


def log_crash(where: str) -> None:
    """把异常写进 ``%LOCALAPPDATA%\\ImageViewer\\logs\\crash.log``。

    打包版没有控制台，Python 的 traceback 会随进程一起消失。写文件是唯一
    能让「双击没反应 / 窗口闪一下就没了」变成可诊断问题的办法。
    """
    import traceback

    try:
        paths.ensure(paths.log_dir())
        with open(paths.log_dir() / "crash.log", "a", encoding="utf-8") as handle:
            handle.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} {where} ===\n")
            traceback.print_exc(file=handle)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 启动参数
# ---------------------------------------------------------------------------
def _resolve_start_path() -> tuple[str | None, str]:
    """确定启动时要打开的文件 / 文件夹，返回 ``(绝对路径, 来源说明)``。

    两条通道按优先级：

    1. ``IMAGEVIEWER_OPEN`` 环境变量 —— 打包后「打开方式」的主通道。
       ``flet build`` 产物的 Dart 外壳会把任何命令行参数当成「开发模式」的页面
       地址，关联命令直接传 ``"%1"`` 会导致 Python 端完全不启动，因此改由启动器
       写环境变量并以**无参数**方式拉起 exe。
    2. 命令行参数 —— 开发期 ``py -3.12 main.py <路径>`` 及控制台脚本。

    不存在的路径直接跳过（关联表里的历史记录可能已指向被删除的文件）。
    """
    candidates: list[tuple[str | None, str]] = [
        (os.environ.get(OPEN_ENV), f"env:{OPEN_ENV}"),
        *((argument, "argv") for argument in sys.argv[1:]),
    ]
    for raw, source in candidates:
        if not raw:
            continue
        candidate = os.path.abspath(raw.strip().strip('"'))
        if os.path.exists(candidate):
            return candidate, source
    return None, "none"


# ---------------------------------------------------------------------------
# 窗口外观
# ---------------------------------------------------------------------------
def _configure_theme(page: ui.Page) -> None:
    """主题与字体：交给 ui 的主题运行时一次下发。

    ``apply_theme`` 会同时写 ``page.theme`` / ``page.dark_theme`` 两棵由品牌色算出的
    完整色板，并设置画布底色 —— cs-ui 组件里的 ``ON_SURFACE_VARIANT`` 这类角色名
    由 Flutter 按这棵树解析，所以深色界面里文字不会变成浅色主题下的深灰。
    字体族不在本项目指定：``state.font_family`` 保持 ``None``，由 cs-ui 按运行
    平台选用系统字体（Windows = Segoe UI + Microsoft YaHei 回退，见 ``ui.core.fonts``）。
    """
    state = ui.theme_state()
    state.set_mode(design.MODE)
    state.set_primary(design.BRAND_PRIMARY)
    ui.apply_theme(page, state)


def _configure_window(page: ui.Page) -> None:
    """窗口属性（尺寸 / 最小尺寸 / 底色）集中下发，此时窗口仍是隐藏的。"""
    # render 有可能把主题重置回默认，这里再钉一次深色模式。
    page.theme_mode = ui.ThemeMode.DARK
    window = page.window
    window.min_width = WINDOW_MIN_WIDTH
    window.min_height = WINDOW_MIN_HEIGHT
    window.width = WINDOW_WIDTH
    window.height = WINDOW_HEIGHT
    # 窗口底衬与界面同色：即使某帧漏画，露出的也是「深色」而不是白色
    window.bgcolor = BG_COLOR


async def _reveal_window(page: ui.Page) -> None:
    """居中 + 深色标题栏 + 显示：三步都在窗口不可见时完成，用户只看到最终结果。"""
    start_show_watchdog(title=WINDOW_TITLE)
    try:
        await page.window.center()          # 隐藏状态下移动，用户看不到任何跳动
        apply_dark_title_bar(WINDOW_TITLE)  # 显示前定好标题栏配色
        page.window.visible = True          # 唯一一次「出现」
        page.window.focused = True          # 同时抢焦点：键盘操作立刻可用
        page.update()
    except Exception as exc:                # 任何意外都不能让程序隐身
        print(f"[boot] reveal failed: {exc!r}", flush=True)
        ensure_visible(WINDOW_TITLE)
        return
    _mark("window visible")


def build_view_model(page: ui.Page, *, start_path: str | None) -> ViewerViewModel:
    """装配一条完整的依赖链，返回可交给视图的 viewmodel。

    顺序是基础设施 → 业务 → 视图模型：谁都不需要知道下游的具体类型，
    除了这一行一行的构造。
    """
    display = LocalDisplay()
    service = ViewerService(
        display=display,
        trash=TrashBin(),
        association=WindowsAssociation(),
        platform=SystemPlatform(),
    )
    return ViewerViewModel(
        service,
        AsyncioRunner(),
        PageTaskScheduler(page),
        start_path=start_path,
    )


# ---------------------------------------------------------------------------
# 页面入口
# ---------------------------------------------------------------------------
async def main(page: ui.Page) -> None:
    """Flet 页面入口：任何异常都先落盘再抛出（打包版没有控制台）。"""
    try:
        await _main(page)
    except BaseException:
        log_crash("main(page)")
        raise


async def _main(page: ui.Page) -> None:
    page.title = WINDOW_TITLE
    page.bgcolor = BG_COLOR
    page.padding = 0
    # 主题（含字体）必须在 render 之前下发，首帧就用上 cs-ui 选定的系统字体。
    _configure_theme(page)
    # 在 render 前捕获初始客户端尺寸（page.width/height 可能陈旧）
    page.on_resize = lambda event: remember_window_size(event.width, event.height)

    start_path, start_source = _resolve_start_path()
    os.environ.pop(OPEN_ENV, None)          # 用掉即清，避免泄漏
    _mark("start path resolved")

    vm = build_view_model(page, start_path=start_path)
    _mark("view model built")

    page.render(build_app(vm, ctrl_probe=ctrl_pressed))   # 构建 UI 树（尚未推送）
    _mark("ui tree built")

    if page.web:
        page.update()                       # 浏览器尺寸不受 Flet 窗口属性控制
        return

    # 窗口尺寸属性须在 render 之后设置，否则会被重置为默认值。
    # 尺寸与 UI 树在同一次 update 中下发，窗口隐藏期间完成，避免「先小窗后跳大」。
    _configure_window(page)
    page.update()
    _mark("ui pushed")

    await _reveal_window(page)

    if os.environ.get("CSIV_SMOKE"):        # 冒烟测试模式：数秒后自动退出
        page.run_task(_smoke_run, page, start_source, start_path)


# ---------------------------------------------------------------------------
# 冒烟
# ---------------------------------------------------------------------------
async def _smoke_run(page: ui.Page, start_source: str, start_path: str | None) -> None:
    """``CSIV_SMOKE=1`` 时的自检输出与自动退出（正常启动不执行）。"""
    print(f"[smoke] argv={sys.argv[1:]} start={start_source} start_path={start_path}", flush=True)
    await asyncio.sleep(2)
    print(
        f"[smoke] window={page.window.width}x{page.window.height} "
        f"client={page.width}x{page.height} fullscreen={page.window.full_screen}",
        flush=True,
    )
    await asyncio.sleep(2)
    print("[smoke] closing window", flush=True)
    try:
        await page.window.close()
    except RuntimeError:
        pass        # 窗口已关闭 → 会话断开，flet 的 close() 会抛 "Session closed"


def run() -> None:
    """启动入口：``py -3.12 main.py`` 与 ``imageviewer`` 控制台脚本共用。"""
    if os.environ.get("CSIV_WEB"):
        # 开发验证模式：以 Web 方式运行（同一套代码，便于截图/交互调试）
        ui.run(main, view=ui.AppView.WEB_BROWSER, port=8550)
        return
    # FLET_APP_HIDDEN：桌面客户端先建窗口但不显示，等 Python 把 UI 布置好再亮出来。
    # 打包版没有这个参数（Python 嵌在 Flutter 进程内），由 pyproject.toml 的
    # [tool.flet.app] hide_window_on_start 达成同样效果。
    try:
        ui.run(main, view=ui.AppView.FLET_APP_HIDDEN)
    except BaseException:
        log_crash("ui.run")
        raise


if __name__ == "__main__":
    run()
