"""Cancellation boundaries that join started workers before releasing recorder ownership."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextvars import ContextVar, copy_context
from threading import Event
from typing import cast

from homeassistant.components.recorder import get_instance
from homeassistant.core import HomeAssistant

work_completed: ContextVar[Callable[[], None] | None] = ContextVar(
    "wrapped_work_completed", default=None
)
cancel_signal: ContextVar[Event | None] = ContextVar("wrapped_cancel_signal", default=None)


class WorkCancelledError(Exception):
    """Stop a worker between bounded queries or reduction batches."""


def work_checkpoint() -> None:
    """Observe cancellation inside a worker without interrupting a live DB statement."""
    if (signal := cancel_signal.get()) is not None and signal.is_set():
        raise WorkCancelledError


async def async_join[T](awaitable: Awaitable[T]) -> T:
    """Drain a started operation even after repeated cancellation, then propagate cancellation."""
    future = asyncio.ensure_future(awaitable)
    finished = asyncio.Event()

    def notify(_future: asyncio.Future[T]) -> None:
        finished.set()

    future.add_done_callback(notify)
    try:
        if not future.done():
            await finished.wait()
        return future.result()
    except asyncio.CancelledError:
        if signal := cancel_signal.get():
            signal.set()
        while not future.done():
            try:
                await finished.wait()
            except asyncio.CancelledError:
                continue
        if not future.cancelled():
            future.exception()
        raise
    finally:
        future.remove_done_callback(notify)


async def async_worker[T](
    hass: HomeAssistant, target: Callable[..., T], *args: object, recorder: bool = False
) -> T:
    """Keep the task alive until executor work stops touching its inputs or DB connection."""
    executor = get_instance(hass) if recorder else hass
    context = copy_context()

    def invoke() -> T:
        work_checkpoint()
        return target(*args)

    result = await async_join(executor.async_add_executor_job(context.run, invoke))
    if listener := work_completed.get():
        listener()
    return cast(T, result)


async def async_recorder[T](hass: HomeAssistant, target: Callable[..., T], *args: object) -> T:
    """Join a query on the recorder's own executor before propagating task cancellation."""
    return await async_worker(hass, target, *args, recorder=True)


# SPEC §5.2: a short pause after each recorder chunk lets the recorder commit its own writes
# between our reads. Tuned against the §9 budgets in #33; tests set it to 0.
CHUNK_PAUSE = 0.01


async def async_pace() -> None:
    """Yield the event loop and leave the recorder executor idle between read chunks."""
    await asyncio.sleep(CHUNK_PAUSE)
