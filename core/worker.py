"""
Background Worker System

Provides reusable classes for running heavy monitoring tasks off the main UI thread.
Uses QThreadPool + QRunnable for efficiency.
"""

from PyQt6.QtCore import QObject, pyqtSignal, QRunnable, QThreadPool


class WorkerSignals(QObject):
    """Signals available from a running worker."""
    result = pyqtSignal(object)
    error = pyqtSignal(tuple)
    finished = pyqtSignal()


class Worker(QRunnable):
    """
    Generic background worker.
    Usage:
        worker = Worker(my_function, arg1, arg2)
        worker.signals.result.connect(...)
        QThreadPool.globalInstance().start(worker)
    """

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()

    def run(self):
        try:
            result = self.fn(*self.args, **self.kwargs)
        except Exception as e:
            import traceback
            self.signals.error.emit((type(e).__name__, str(e), traceback.format_exc()))
        else:
            self.signals.result.emit(result)
        finally:
            self.signals.finished.emit()


class MonitorWorkerPool:
    """Convenience wrapper around QThreadPool for monitoring tasks."""

    def __init__(self, max_threads: int = 4):
        self.pool = QThreadPool()
        self.pool.setMaxThreadCount(max_threads)

    def run(self, fn, *args, on_result=None, on_error=None, on_finished=None, **kwargs):
        worker = Worker(fn, *args, **kwargs)

        if on_result:
            worker.signals.result.connect(on_result)
        if on_error:
            worker.signals.error.connect(on_error)
        if on_finished:
            worker.signals.finished.connect(on_finished)

        self.pool.start(worker)

    def shutdown(self):
        self.pool.waitForDone(3000)
