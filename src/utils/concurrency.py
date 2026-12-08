"""Concurrency primitives compatible with single-threaded serverless runtimes.

Cloudflare's Pyodide runtime can import threading, but native locks and
semaphores are not functional there. The API's guarded sections are synchronous
and do not yield, so inline primitives are safe within one Worker isolate.
"""
from __future__ import annotations

import os
import threading


class _InlinePrimitive:
    def __init__(self, value: int = 1):
        self.value = value

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        return True

    def release(self, n: int = 1) -> None:
        return None

    def locked(self) -> bool:
        return False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class _InlineLocal:
    pass


def _worker_runtime() -> bool:
    return os.environ.get("DEAL_INTEL_CLOUDFLARE_WORKER") == "1"


def make_lock():
    return _InlinePrimitive() if _worker_runtime() else threading.Lock()


def make_semaphore(value: int = 1):
    return _InlinePrimitive(value) if _worker_runtime() else threading.BoundedSemaphore(value)


def make_local():
    return _InlineLocal() if _worker_runtime() else threading.local()


def get_ident() -> int:
    return 0 if _worker_runtime() else threading.get_ident()
