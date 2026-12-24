"""Travaux asynchrones exécutés hors du fil graphique."""

from __future__ import annotations

import logging
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, Signal, Slot

LOGGER = logging.getLogger(__name__)


class WorkerSignals(QObject):
    finished = Signal(object)
    failed = Signal(str)


class Worker(QRunnable):
    def __init__(self, function: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self.function = function
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()
        self.callbacks: QObject | None = None

    @Slot()
    def run(self) -> None:
        try:
            result = self.function(*self.args, **self.kwargs)
        except Exception as exc:
            LOGGER.exception("Erreur dans une tâche asynchrone")
            self.signals.failed.emit(str(exc))
        else:
            self.signals.finished.emit(result)


class TaskCallbacks(QObject):
    """Récepteur QObject vivant dans le fil graphique."""

    def __init__(
        self,
        on_success: Callable[[Any], None],
        on_failure: Callable[[str], None],
    ) -> None:
        super().__init__()
        self._on_success = on_success
        self._on_failure = on_failure

    @Slot(object)
    def handle_success(self, result: Any) -> None:
        self._on_success(result)

    @Slot(str)
    def handle_failure(self, message: str) -> None:
        self._on_failure(message)


def bind_worker(
    worker: Worker,
    on_success: Callable[[Any], None],
    on_failure: Callable[[str], None],
) -> Worker:
    callbacks = TaskCallbacks(on_success, on_failure)
    worker.callbacks = callbacks
    worker.signals.finished.connect(callbacks.handle_success)
    worker.signals.failed.connect(callbacks.handle_failure)
    return worker
