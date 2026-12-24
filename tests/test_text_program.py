from __future__ import annotations

import codecs
import hashlib
import tempfile
import unittest
from pathlib import Path

from opendnc.core.errors import InvalidProgramError
from opendnc.core.text_program import TextProgram


class TextProgramTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._temp.name)
        self.addCleanup(self._temp.cleanup)

    def _write(self, name: str, content: bytes) -> Path:
        path = self.tmp / name
        path.write_bytes(content)
        return path

    def test_reader_never_modifies_file(self) -> None:
        content = "O1000\n(pièce été)\nG0 X10\nM30\n".encode("utf-8")
        path = self._write("piece.NC", content)
        before_stat = path.stat()
        before_hash = hashlib.sha256(path.read_bytes()).hexdigest()

        reader = TextProgram(path, page_size=2)
        self.assertEqual(reader.name, "piece.NC")
        self.assertEqual(reader.size, len(content))
        self.assertEqual(reader.count_lines(), 4)
        self.assertEqual(reader.read_page(0), ["O1000", "(pièce été)"])
        self.assertEqual(reader.read_page(1), ["G0 X10", "M30"])
        self.assertEqual(reader.find_next_line("m30", 0), 3)

        after_stat = path.stat()
        self.assertEqual(after_stat.st_mtime_ns, before_stat.st_mtime_ns)
        self.assertEqual(
            hashlib.sha256(path.read_bytes()).hexdigest(), before_hash
        )

    def test_line_count_edge_cases(self) -> None:
        path = self._write("sans_fin.NC", b"ligne1\nligne2\nligne3")
        reader = TextProgram(path)
        self.assertEqual(reader.count_lines(), 3)
        self.assertEqual(reader.read_lines(0, 10), ["ligne1", "ligne2", "ligne3"])

        empty = self._write("vide.NC", b"")
        self.assertEqual(TextProgram(empty).count_lines(), 0)
        self.assertEqual(TextProgram(empty).read_lines(0, 10), [])

    def test_encoding_detection(self) -> None:
        utf8_bom = self._write("bom.NC", b"\xef\xbb\xbfG0\n")
        reader = TextProgram(utf8_bom)
        self.assertEqual(reader.encoding, "utf-8-sig")
        self.assertEqual(reader.read_lines(0, 1), ["G0"])

        cp1252 = self._write("cp1252.NC", b"G0 ; pi\xe8ce\n")
        reader = TextProgram(cp1252)
        self.assertEqual(reader.encoding, "cp1252")
        self.assertEqual(reader.read_lines(0, 1), ["G0 ; pièce"])
        self.assertEqual(reader.count_lines(), 1)

        utf16 = self._write("utf16.NC", "G0 pièce\nM30\n".encode("utf-16"))
        reader = TextProgram(utf16)
        self.assertEqual(reader.encoding, "utf-16")
        self.assertEqual(reader.read_lines(0, 5), ["G0 pièce", "M30"])
        self.assertEqual(reader.count_lines(), 2)

        utf32 = self._write(
            "utf32.NC", codecs.BOM_UTF32_LE + "G0 pièce\nM30\n".encode("utf-32-le")
        )
        reader = TextProgram(utf32)
        self.assertEqual(reader.encoding, "utf-32")
        self.assertEqual(reader.read_lines(0, 5), ["G0 pièce", "M30"])
        self.assertEqual(reader.count_lines(), 2)

        prefix = "a" * (65535 - 1) + "é"
        long_utf8 = self._write("long_utf8.NC", (prefix + "\nM30\n").encode("utf-8"))
        reader = TextProgram(long_utf8)
        self.assertEqual(reader.encoding, "utf-8")
        self.assertEqual(reader.read_lines(0, 5), [prefix, "M30"])
        self.assertEqual(reader.count_lines(), 2)

    def test_line_endings_crlf_and_cr(self) -> None:
        path = self._write("fins.NC", b"G0\r\nG1\rM30\r\n")
        reader = TextProgram(path)
        self.assertEqual(reader.count_lines(), 3)
        self.assertEqual(reader.read_lines(0, 10), ["G0", "G1", "M30"])

        large = self._write("grand_crlf.NC", b"X" * (1024 * 1024 - 1) + b"\r\nM30")
        reader = TextProgram(large)
        self.assertEqual(reader.count_lines(), 2)
        self.assertEqual(reader.read_lines(0, 10), ["X" * (1024 * 1024 - 1), "M30"])

    def test_search_wraps_and_case_options(self) -> None:
        path = self._write(
            "recherche.NC", "G0 X0\nG1 X10 ; Fin\nM30\n".encode("utf-8")
        )
        reader = TextProgram(path)
        self.assertEqual(reader.find_next_line("fin", 0), 1)
        self.assertEqual(reader.find_next_line("G0", 1), 0)
        self.assertIsNone(reader.find_next_line("G0", 1, wrap=False))
        self.assertEqual(reader.find_next_line("G1", 0, ignore_case=False), 1)
        self.assertIsNone(reader.find_next_line("g1", 0, ignore_case=False))
        self.assertIsNone(reader.find_next_line("", 0))
        self.assertIsNone(reader.find_next_line("absent", 0))
        self.assertEqual(reader.find_next_line("M30", 99), 2)

    def test_progressive_reading_large_file(self) -> None:
        lines = [f"N{index} G1 X{index} F100" for index in range(2500)]
        content = ("\n".join(lines) + "\n").encode("utf-8")
        path = self._write("gros.NC", content)
        before_hash = hashlib.sha256(content).hexdigest()

        reader = TextProgram(path, page_size=500)
        self.assertEqual(reader.count_lines(), 2500)
        self.assertEqual(reader.read_page(0)[0], "N0 G1 X0 F100")
        self.assertEqual(len(reader.read_page(0)), 500)
        self.assertEqual(reader.read_page(4)[0], "N2000 G1 X2000 F100")
        self.assertEqual(len(reader.read_page(4)), 500)
        self.assertEqual(reader.read_page(5), [])
        self.assertEqual(reader.find_next_line("N2499", 0), 2499)
        self.assertEqual(reader.find_next_line("N0", 1), 0)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before_hash)

    def test_missing_file_raises(self) -> None:
        with self.assertRaises(InvalidProgramError):
            TextProgram(self.tmp / "absent.NC")

    def test_line_number_offsets_are_supported_by_slicing(self) -> None:
        path = self._write(
            "pages.NC", "".join(f"ligne {i}\n" for i in range(1, 251)).encode()
        )
        reader = TextProgram(path, page_size=100)
        self.assertEqual(reader.read_lines(200, 100), [f"ligne {i}" for i in range(201, 251)])
        self.assertEqual(reader.read_lines(100, 2), ["ligne 101", "ligne 102"])


if __name__ == "__main__":
    unittest.main()
