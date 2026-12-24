"""Interface commune des pilotes de communication machine.

Aucun paramètre propre à une commande numérique n'est défini par défaut.
Les valeurs réelles doivent provenir de la documentation constructeur et
de tests sur la machine concernée.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from ..config.models import FeaturesConfig, MachineManifest
from ..core.errors import ConfigError, OpenDNCError

VALID_DATA_BITS = {5, 6, 7, 8}
VALID_PARITY = {"NONE", "EVEN", "ODD", "MARK", "SPACE"}
VALID_STOP_BITS = {"1", "1.5", "2"}


class CommunicationError(OpenDNCError):
    """Erreur de communication avec la commande numérique."""


class CommunicationUnavailableError(CommunicationError):
    """Fonction de communication non implémentée ou désactivée."""


@dataclass(frozen=True)
class SerialSettings:
    port: str | None = None
    baudrate: int | None = None
    data_bits: int | None = None
    parity: str | None = None
    stop_bits: str | None = None
    flow_control: str | None = None
    protocol: str | None = None

    def missing_fields(self) -> tuple[str, ...]:
        fields = (
            "port",
            "baudrate",
            "data_bits",
            "parity",
            "stop_bits",
            "flow_control",
        )
        return tuple(name for name in fields if getattr(self, name) in (None, ""))

    def validate(self) -> None:
        if self.port is not None and (
            not isinstance(self.port, str) or not self.port.strip()
        ):
            raise ValueError("port invalide")
        if self.baudrate is not None and (
            type(self.baudrate) is not int or self.baudrate <= 0
        ):
            raise ValueError("baudrate invalide")
        if self.data_bits is not None and (
            type(self.data_bits) is not int or self.data_bits not in VALID_DATA_BITS
        ):
            raise ValueError("data_bits doit valoir 5, 6, 7 ou 8")
        if self.parity is not None and (
            not isinstance(self.parity, str)
            or self.parity.strip().upper() not in VALID_PARITY
        ):
            raise ValueError("parité invalide")
        if self.stop_bits is not None and (
            not isinstance(self.stop_bits, str)
            or self.stop_bits.strip() not in VALID_STOP_BITS
        ):
            raise ValueError("bits d'arrêt invalides")
        if self.flow_control is not None and (
            not isinstance(self.flow_control, str)
            or not self.flow_control.strip()
        ):
            raise ValueError("contrôle de flux invalide")
        if self.protocol is not None and (
            not isinstance(self.protocol, str) or not self.protocol.strip()
        ):
            raise ValueError("protocole invalide")


@dataclass(frozen=True)
class DriverCapabilities:
    send: bool = False
    receive: bool = False
    drip_feed: bool = False


@dataclass(frozen=True)
class LinkStatus:
    state: str
    detail: str


class CommunicationDriver(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError

    @property
    @abstractmethod
    def capabilities(self) -> DriverCapabilities:
        raise NotImplementedError

    @abstractmethod
    def status(self) -> LinkStatus:
        raise NotImplementedError

    @abstractmethod
    def connect(self, settings: SerialSettings) -> None:
        raise NotImplementedError

    @abstractmethod
    def disconnect(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def send_program(self, program_path: Path) -> None:
        raise NotImplementedError

    @abstractmethod
    def receive_program(self, destination: Path) -> None:
        raise NotImplementedError

    @abstractmethod
    def start_drip_feed(self, program_path: Path) -> None:
        raise NotImplementedError

    @abstractmethod
    def stop_drip_feed(self) -> None:
        raise NotImplementedError


def create_driver(
    manifest: MachineManifest, features: FeaturesConfig
) -> CommunicationDriver:
    from .disabled import DisabledSerialDriver

    if features.is_enabled("serial_transfer") or features.is_enabled("drip_feed"):
        raise ConfigError(
            "Les fonctionnalités de transfert RS232 ne sont pas implémentées "
            "dans cette version d'OpenDNC"
        )
    return DisabledSerialDriver(manifest)
