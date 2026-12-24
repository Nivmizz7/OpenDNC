"""Architecture de communication machine (RS232, transfert, drip-feed)."""

from .base import (
    CommunicationDriver,
    CommunicationError,
    CommunicationUnavailableError,
    DriverCapabilities,
    LinkStatus,
    SerialSettings,
    create_driver,
)
from .disabled import DisabledSerialDriver

__all__ = [
    "CommunicationDriver",
    "CommunicationError",
    "CommunicationUnavailableError",
    "DisabledSerialDriver",
    "DriverCapabilities",
    "LinkStatus",
    "SerialSettings",
    "create_driver",
]
