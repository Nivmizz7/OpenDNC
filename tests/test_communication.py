from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from opendnc.communication import (
    CommunicationUnavailableError,
    DisabledSerialDriver,
    SerialSettings,
    create_driver,
)
from opendnc.config.models import FeaturesConfig
from opendnc.config.profile import validate_features, validate_manifest
from opendnc.core.errors import ConfigError
from tests.helpers import base_features, base_manifest


class CommunicationTests(unittest.TestCase):
    def test_serial_settings_have_no_invented_defaults(self) -> None:
        settings = SerialSettings()
        self.assertIsNone(settings.port)
        self.assertIsNone(settings.baudrate)
        self.assertIsNone(settings.data_bits)
        self.assertIsNone(settings.parity)
        self.assertIsNone(settings.stop_bits)
        self.assertIsNone(settings.flow_control)
        self.assertIsNone(settings.protocol)
        self.assertEqual(
            settings.missing_fields(),
            (
                "port",
                "baudrate",
                "data_bits",
                "parity",
                "stop_bits",
                "flow_control",
            ),
        )
        settings.validate()

        complete = SerialSettings(
            port="COM1",
            baudrate=9600,
            data_bits=7,
            parity="even",
            stop_bits="1",
            flow_control="RTSCTS",
            protocol="test",
        )
        self.assertEqual(complete.missing_fields(), ())
        complete.validate()

    def test_serial_settings_validation_rejects_invalid_values(self) -> None:
        invalid_settings = [
            SerialSettings(port=" "),
            SerialSettings(baudrate=0),
            SerialSettings(baudrate=True),
            SerialSettings(data_bits=9),
            SerialSettings(parity="INCONNUE"),
            SerialSettings(parity=1),
            SerialSettings(stop_bits="3"),
            SerialSettings(flow_control=" "),
            SerialSettings(protocol=" "),
            SerialSettings(protocol=1),
        ]
        for settings in invalid_settings:
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                settings.validate()

    def test_disabled_driver_refuses_all_transfers(self) -> None:
        manifest = validate_manifest(base_manifest())
        features = validate_features(base_features())
        driver = create_driver(manifest, features)
        self.assertIsInstance(driver, DisabledSerialDriver)
        self.assertEqual(driver.name, "rs232-disabled")
        self.assertFalse(driver.capabilities.send)
        self.assertFalse(driver.capabilities.receive)
        self.assertFalse(driver.capabilities.drip_feed)
        status = driver.status()
        self.assertEqual(status.state, "disabled")
        self.assertIn("non implémentée", status.detail)

        with tempfile.TemporaryDirectory() as temp_dir:
            program = Path(temp_dir) / "piece.NC"
            program.write_text("G0\n", encoding="utf-8")
            with self.assertRaises(CommunicationUnavailableError):
                driver.connect(SerialSettings())
            with self.assertRaises(CommunicationUnavailableError):
                driver.send_program(program)
            with self.assertRaises(CommunicationUnavailableError):
                driver.receive_program(program)
            with self.assertRaises(CommunicationUnavailableError):
                driver.start_drip_feed(program)
        driver.disconnect()
        driver.stop_drip_feed()

    def test_serial_features_cannot_be_enabled(self) -> None:
        with self.assertRaises(ConfigError):
            validate_features(base_features(serial_transfer=True))
        with self.assertRaises(ConfigError):
            validate_features(base_features(drip_feed=True))

        manifest = validate_manifest(base_manifest())
        with self.assertRaises(ConfigError):
            create_driver(
                manifest,
                FeaturesConfig(enabled=base_features(serial_transfer=True)),
            )


if __name__ == "__main__":
    unittest.main()
