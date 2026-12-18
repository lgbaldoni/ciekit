import queue

from PySide6.QtCore import QObject, QThread, Signal


class _JobResult(QObject):
    done = Signal(object)
    failed = Signal(str)


class CardWorkerThread(QThread):
    """Serializza tutte le chiamate a libopencie-pkcs11 su un unico thread."""

    def __init__(self):
        super().__init__()
        self._queue = queue.Queue()
        self._active_emitters = set()
        self._pending_user_jobs = 0  # letto e scritto solo dal thread UI

    def submit(self, fn, on_done=None, on_error=None, background=False):
        """Accoda fn. I job non background bloccano la chiusura finché non terminano."""
        emitter = _JobResult()
        self._active_emitters.add(emitter)
        if not background:
            self._pending_user_jobs += 1

        def _finish():
            self._active_emitters.discard(emitter)
            if not background:
                self._pending_user_jobs -= 1

        def _on_done(res):
            _finish()
            if on_done:
                on_done(res)

        def _on_failed(err):
            _finish()
            if on_error:
                on_error(err)

        emitter.done.connect(_on_done)
        emitter.failed.connect(_on_failed)
        self._queue.put((fn, emitter))

    def is_busy(self) -> bool:
        return self._pending_user_jobs > 0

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
        """Scarta i job in coda, attende quello in corso e termina il thread."""
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        self._queue.put(None)
        self.wait()
