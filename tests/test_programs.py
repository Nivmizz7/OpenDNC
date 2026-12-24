from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from opendnc.core.errors import (
    CopyVerificationError,
    InvalidProgramError,
    ProgramError,
    SourceUnavailableError,
)
from opendnc.core.hashing import copy_stream_and_hash, sha256_file
from opendnc.core.history import HistoryStore, read_log_tail
from opendnc.core.programs import ProgramManager
from opendnc.core.state import StateStore
from tests.helpers import make_config_service


class ProgramManagerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._temp.name)
        self.addCleanup(self._temp.cleanup)
        self.nas_dir = self.tmp / "nas"
        self.nas_dir.mkdir()
        self.service = make_config_service(self.tmp, nas_path=str(self.nas_dir))
        self.paths = self.service.paths
        self.manager = self._new_manager()

    def _new_manager(self, nas_path: str | None = None) -> ProgramManager:
        settings = self.service.settings
        return ProgramManager(
            self.paths,
            nas_path if nas_path is not None else settings.nas_program_path,
            settings.extensions,
        )

    def _write_nas(self, relative: str, content: bytes | str) -> Path:
        path = self.nas_dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
        return path

    def test_list_programs_filters_extensions_subfolders_and_search(self) -> None:
        self._write_nas("alpha.NC", "G0 X0\n")
        self._write_nas("beta.iso", "G1 Y2\n")
        self._write_nas("notes.pdf", "non programme")
        self._write_nas("sous_dossier/gamma.MPF", "G2\n")
        self._write_nas("pièce_été.NC", "G3\n")
        self._write_nas("empty.TXT", b"")

        outside = self.tmp / "outside"
        outside.mkdir()
        (outside / "delta.NC").write_text("dehors", encoding="utf-8")
        try:
            (self.nas_dir / "lien").symlink_to(outside, target_is_directory=True)
        except OSError:
            pass

        entries = self.manager.list_programs()
        relative_paths = [entry.relative_path for entry in entries]
        self.assertEqual(
            relative_paths,
            [
                "alpha.NC",
                "beta.iso",
                "empty.TXT",
                "pièce_été.NC",
                "sous_dossier/gamma.MPF",
            ],
        )
        self.assertNotIn("delta.NC", " ".join(relative_paths))

        found = self.manager.list_programs("GAMMA")
        self.assertEqual([e.relative_path for e in found], ["sous_dossier/gamma.MPF"])

        accented = self.manager.list_programs("PIÈCE_ÉTÉ")
        self.assertEqual([e.relative_path for e in accented], ["pièce_été.NC"])

        entry = next(e for e in entries if e.relative_path == "alpha.NC")
        self.assertEqual(entry.name, "alpha.NC")
        self.assertGreater(entry.size, 0)
        self.assertGreater(entry.modified_timestamp, 0)

    def test_unavailable_nas_and_permission_errors(self) -> None:
        missing = self._new_manager(str(self.tmp / "absent"))
        status = missing.check_nas()
        self.assertFalse(status.available)
        self.assertIn("introuvable", status.message)
        with self.assertRaises(SourceUnavailableError):
            missing.list_programs()
        with self.assertRaises(SourceUnavailableError):
            missing.load_program("alpha.NC")
        self.assertIsNone(missing.active_program())

        file_path = self.tmp / "fichier-nas"
        file_path.write_text("x", encoding="utf-8")
        not_dir = self._new_manager(str(file_path))
        self.assertFalse(not_dir.check_nas().available)
        with self.assertRaises(SourceUnavailableError):
            not_dir.list_programs()

        with mock.patch(
            "opendnc.core.programs.os.scandir", side_effect=PermissionError()
        ):
            status = self.manager.check_nas()
            self.assertFalse(status.available)
            self.assertIn("Accès refusé", status.message)
            with self.assertRaises(SourceUnavailableError):
                self.manager.list_programs()

    def test_load_program_secure_copy_sha_state_and_history(self) -> None:
        content = b"G90\nG0 X10 Y20\nG1 Z-5 F100\nM30\n"
        source = self._write_nas("atelier/pièce_été.NC", content)
        original_stat = source.stat()

        active = self.manager.load_program("atelier/pièce_été.NC")
        expected_hash = hashlib.sha256(content).hexdigest()

        self.assertEqual(active.relative_path, "atelier/pièce_été.NC")
        self.assertEqual(active.name, "pièce_été.NC")
        self.assertEqual(active.sha256, expected_hash)
        self.assertEqual(active.size, len(content))
        self.assertEqual(active.source_path, str(source.resolve()))
        local_path = Path(active.local_path)
        self.assertEqual(local_path, self.paths.programs_dir / "atelier" / "pièce_été.NC")
        self.assertEqual(local_path.read_bytes(), content)
        self.assertEqual(source.stat().st_mtime_ns, original_stat.st_mtime_ns)
        self.assertEqual(list(self.paths.temp_dir.iterdir()), [])
        self.assertEqual(self.manager.active_program(), active)

        state_payload = self.manager.state.path.read_text(encoding="utf-8")
        self.assertIn(expected_hash, state_payload)
        events = self.manager.history.recent()
        self.assertEqual(events[-1].event, "load_success")
        self.assertEqual(events[-1].sha256, expected_hash)
        self.assertEqual(events[-1].program, "atelier/pièce_été.NC")

    def test_load_large_file(self) -> None:
        block = b"G1 X123.456 Y789.012 Z-45.678 F500\n"
        content = block * 60000
        self.assertGreater(len(content), 2_000_000)
        self._write_nas("gros.NC", content)
        active = self.manager.load_program("gros.NC")
        self.assertEqual(active.size, len(content))
        self.assertEqual(active.sha256, hashlib.sha256(content).hexdigest())
        self.assertEqual(Path(active.local_path).read_bytes(), content)

    def test_invalid_files_and_paths_rejected(self) -> None:
        self._write_nas("notes.pdf", "pdf")
        self._write_nas("vide.NC", b"")
        valid = self._write_nas("ok.NC", "G0\n")
        (self.nas_dir / "dossier.NC").mkdir()

        cases = [
            "notes.pdf",
            "absent.NC",
            "vide.NC",
            "dossier.NC",
            "../dehors.NC",
            "sous/../../ok.NC",
            str(valid),
            "",
        ]
        for relative in cases:
            with self.subTest(relative=relative), self.assertRaises(InvalidProgramError):
                self.manager.load_program(relative)

        self.assertIsNone(self.manager.active_program())
        events = self.manager.history.recent()
        self.assertTrue(events)
        self.assertTrue(all(event.event == "load_failed" for event in events))

    def test_failure_keeps_active_program_and_previous_local_file(self) -> None:
        self._write_nas("piece.NC", "G0 version 1\n")
        first = self.manager.load_program("piece.NC")
        local_path = Path(first.local_path)
        self.assertEqual(local_path.read_text(encoding="utf-8"), "G0 version 1\n")

        self._write_nas("piece.NC", "G0 version 2\n")
        with mock.patch(
            "opendnc.core.programs.sha256_file", return_value="0" * 64
        ):
            with self.assertRaises(CopyVerificationError):
                self.manager.load_program("piece.NC")

        self.assertEqual(self.manager.active_program(), first)
        self.assertEqual(local_path.read_text(encoding="utf-8"), "G0 version 1\n")
        self.assertEqual(list(self.paths.temp_dir.iterdir()), [])
        last_event = self.manager.history.recent()[-1]
        self.assertEqual(last_event.event, "load_failed")
        self.assertIn("SHA-256", last_event.message or "")

    def test_invalid_new_program_keeps_other_active_and_local_programs(self) -> None:
        self._write_nas("bon.NC", "G0\n")
        self._write_nas("mauvais.NC", b"")
        active = self.manager.load_program("bon.NC")

        with self.assertRaises(InvalidProgramError):
            self.manager.load_program("mauvais.NC")

        self.assertEqual(self.manager.active_program(), active)
        self.assertTrue((self.paths.programs_dir / "bon.NC").is_file())
        self.assertFalse((self.paths.programs_dir / "mauvais.NC").exists())

    def test_state_save_failure_restores_previous_local_file(self) -> None:
        self._write_nas("piece.NC", "G0 version 1\n")
        first = self.manager.load_program("piece.NC")
        local_path = Path(first.local_path)

        self._write_nas("piece.NC", "G0 version 3\n")
        with mock.patch.object(
            self.manager.state,
            "save_active",
            side_effect=ProgramError("disque plein"),
        ):
            with self.assertRaises(ProgramError):
                self.manager.load_program("piece.NC")

        self.assertEqual(self.manager.active_program(), first)
        self.assertEqual(local_path.read_text(encoding="utf-8"), "G0 version 1\n")
        self.assertEqual(
            sorted(path.name for path in self.paths.programs_dir.iterdir()),
            ["piece.NC"],
        )
        self.assertEqual(list(self.paths.temp_dir.iterdir()), [])

        self._write_nas("nouveau.NC", "G0 nouveau\n")
        with mock.patch.object(
            self.manager.state,
            "save_active",
            side_effect=ProgramError("disque plein"),
        ):
            with self.assertRaises(ProgramError):
                self.manager.load_program("nouveau.NC")
        self.assertEqual(self.manager.active_program(), first)
        self.assertFalse((self.paths.programs_dir / "nouveau.NC").exists())

    def test_source_changed_during_copy_is_rejected(self) -> None:
        source = self._write_nas("change.NC", "G0\n")
        original_copy = copy_stream_and_hash

        def changing_copy(src: Path, dst: Path, chunk_size: int = 1024):
            result = original_copy(src, dst, chunk_size)
            source.write_text("G0 modifié pendant la copie\n", encoding="utf-8")
            return result

        with mock.patch(
            "opendnc.core.programs.copy_stream_and_hash",
            side_effect=changing_copy,
        ):
            with self.assertRaises(CopyVerificationError):
                self.manager.load_program("change.NC")
        self.assertIsNone(self.manager.active_program())
        self.assertFalse((self.paths.programs_dir / "change.NC").exists())
        self.assertEqual(list(self.paths.temp_dir.iterdir()), [])

    def test_update_settings_changes_nas_and_extensions(self) -> None:
        other_nas = self.tmp / "autre_nas"
        other_nas.mkdir()
        (other_nas / "un.NC").write_text("G0\n", encoding="utf-8")
        (other_nas / "deux.ISO").write_text("G1\n", encoding="utf-8")

        self.manager.update_settings(str(other_nas), [".nc"])
        entries = self.manager.list_programs()
        self.assertEqual([entry.relative_path for entry in entries], ["un.NC"])
        self.assertEqual(self.manager.extensions, (".NC",))

    def test_hashing_helpers(self) -> None:
        source = self.tmp / "source.bin"
        destination = self.tmp / "dest.bin"
        content = b"abc" * 100000
        source.write_bytes(content)
        source_hash, written = copy_stream_and_hash(source, destination, chunk_size=4096)
        self.assertEqual(written, len(content))
        self.assertEqual(source_hash, hashlib.sha256(content).hexdigest())
        self.assertEqual(sha256_file(destination), source_hash)
        self.assertEqual(destination.read_bytes(), content)

    def test_state_and_history_tolerance(self) -> None:
        self.paths.state_file.write_text("pas du json", encoding="utf-8")
        self.assertIsNone(StateStore(self.paths.state_file).load_active())

        history = HistoryStore(self.paths.history_file)
        history.record("load_success", program="a.NC")
        history.record("load_failed", program="b.NC", message="erreur")
        with self.paths.history_file.open("a", encoding="utf-8") as handle:
            handle.write("ligne invalide\n")
        events = history.recent(10)
        self.assertEqual([event.program for event in events], ["a.NC", "b.NC"])
        self.assertEqual(history.recent(1)[0].program, "b.NC")
        self.assertEqual(history.recent(0), [])

        log_file = self.paths.log_file
        log_file.write_text("ligne 1\nligne 2\nligne 3\n", encoding="utf-8")
        self.assertEqual(read_log_tail(log_file, 2), "ligne 2\nligne 3\n")
        self.assertEqual(read_log_tail(self.tmp / "absent.log", 5), "")


if __name__ == "__main__":
    unittest.main()
