import queue
from PySide6.QtCore import QObject, QThread, Signal

class _JobResult(QObject):
    done = Signal(object)
    failed = Signal(str)

class CardWorkerThread(QThread):
    def __init__(self):
        super().__init__()
        self._queue = queue.Queue()
        self._active_emitters = set()

    def submit(self, fn, on_done=None, on_error=None):
        emitter = _JobResult()
        self._active_emitters.add(emitter)

        def _cleanup_done(res):
            self._active_emitters.discard(emitter)
            if on_done:
                on_done(res)

        def _cleanup_err(err):
            self._active_emitters.discard(emitter)
            if on_error:
                on_error(err)

        emitter.done.connect(_cleanup_done)
        emitter.failed.connect(_cleanup_err)
        self._queue.put((fn, emitter))

    def run(self):
        while True:
            item = self._queue.get()
            if item is None:
                break
            fn, emitter = item
            try:
                res = fn()
                emitter.done.emit(res)
            except Exception as exc:
                emitter.failed.emit(str(exc))

    def stop(self):
        self._queue.put(None)
        self.wait(1000)
