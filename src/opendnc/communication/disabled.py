"""Pilote de communication désactivé pour la première version."""

from __future__ import annotations

from pathlib import Path

from ..config.models import MachineManifest
from .base import (
    CommunicationDriver,
    CommunicationUnavailableError,
    DriverCapabilities,
    LinkStatus,
    SerialSettings,
)


class DisabledSerialDriver(CommunicationDriver):
    def __init__(self, manifest: MachineManifest) -> None:
        self._manifest = manifest

    @property
    def name(self) -> str:
        return "rs232-disabled"

    @property
    def capabilities(self) -> DriverCapabilities:
        return DriverCapabilities(send=False, receive=False, drip_feed=False)

    def status(self) -> LinkStatus:
        controller = self._manifest.controller
        return LinkStatus(
            state="disabled",
            detail=(
                "RS232 désactivé — transmission non implémentée "
                f"({controller.manufacturer} {controller.model})"
            ),
        )

    def _unavailable(self) -> CommunicationUnavailableError:
        return CommunicationUnavailableError(
            "La transmission RS232 n'est pas implémentée dans cette version "
            "d'OpenDNC. Aucune donnée n'a été envoyée."
        )

    def connect(self, settings: SerialSettings) -> None:
        raise self._unavailable()

    def disconnect(self) -> None:
        return None

    def send_program(self, program_path: Path) -> None:
        raise self._unavailable()

    def receive_program(self, destination: Path) -> None:
        raise self._unavailable()

    def start_drip_feed(self, program_path: Path) -> None:
        raise self._unavailable()

    def stop_drip_feed(self) -> None:
        return None
