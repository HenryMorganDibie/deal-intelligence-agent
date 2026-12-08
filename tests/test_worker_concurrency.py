import os
import unittest
from unittest.mock import patch

from src.utils.concurrency import get_ident, make_local, make_lock, make_semaphore


class WorkerConcurrencyTests(unittest.TestCase):
    def test_inline_primitives_are_usable_without_native_threads(self):
        with patch.dict(os.environ, {"DEAL_INTEL_CLOUDFLARE_WORKER": "1"}):
            lock = make_lock()
            with lock:
                self.assertTrue(lock.acquire())
            semaphore = make_semaphore(3)
            with semaphore:
                self.assertTrue(semaphore.acquire())
            local = make_local()
            local.value = "isolate-local"
            self.assertEqual(local.value, "isolate-local")
            self.assertEqual(get_ident(), 0)

    def test_hosted_runtime_uses_native_thread_primitives_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            lock = make_lock()
            self.assertTrue(lock.acquire(blocking=False))
            lock.release()
            semaphore = make_semaphore(2)
            self.assertTrue(semaphore.acquire(blocking=False))
            semaphore.release()
            self.assertIsNotNone(make_local())


if __name__ == "__main__":
    unittest.main()
