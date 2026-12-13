from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter

_active: ContextVar[dict[str, float] | None] = ContextVar('turn_timings', default=None)


@contextmanager
def collect_timings():
    values: dict[str, float] = {}
    token = _active.set(values)
    try:
        yield values
    finally:
        _active.reset(token)


@contextmanager
def time_stage(name: str):
    values = _active.get()
    if values is None:
        yield
        return
    started = perf_counter()
    try:
        yield
    finally:
        values[name] = values.get(name, 0) + (perf_counter() - started) * 1000


def server_timing(values: dict[str, float]) -> str:
    return ', '.join(f'{name};dur={duration:.1f}' for name, duration in values.items())
