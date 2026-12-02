"""视图模型层向外要的两样东西（依赖倒置的接口端）。

``viewmodel`` 是纯 Python：不 import UI 框架、不碰控件、不读全局可变状态。
它做不到的两件事由外部注入 —— 否则单测也得起事件循环、起线程池：

* :class:`BackgroundRunner` —— 把阻塞调用挪出 UI 线程；
* :class:`TaskScheduler` —— 把协程挂到事件循环，取消与页面生命周期对齐。
"""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from typing import Any, Protocol, TypeVar

__all__ = ["BackgroundRunner", "TaskScheduler"]

T = TypeVar("T")


class BackgroundRunner(Protocol):
    """在后台执行同步调用，返回其结果。"""

    async def run(self, work: Callable[[], T]) -> T:
        ...


class TaskScheduler(Protocol):
    """把协程排上事件循环，并允许取消。

    ``spawn`` 的返回值由实现决定，只需原样交给 :meth:`cancel`。
    """

    def spawn(self, coro: Coroutine[Any, Any, Any]) -> Any:
        ...

    def cancel(self, handle: Any) -> None:
        ...
