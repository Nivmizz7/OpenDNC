"""Lecture en lecture seule des fichiers de programmes texte/ISO."""

from __future__ import annotations

import codecs
from itertools import islice
from pathlib import Path
from typing import Iterator

from .errors import InvalidProgramError

DEFAULT_PAGE_SIZE = 2000


class TextProgram:
    def __init__(self, path: Path, page_size: int = DEFAULT_PAGE_SIZE) -> None:
        self.path = Path(path)
        if not self.path.is_file():
            raise InvalidProgramError(f"Fichier introuvable : {self.path}")
        self.page_size = max(1, page_size)
        self._encoding = self._detect_encoding()

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def size(self) -> int:
        return self.path.stat().st_size

    @property
    def encoding(self) -> str:
        return self._encoding

    def _detect_encoding(self) -> str:
        try:
            with self.path.open("rb") as handle:
                sample = handle.read(65536)
        except OSError as exc:
            raise InvalidProgramError(
                f"Impossible de lire le programme {self.path.name} : {exc}"
            ) from exc
        if sample.startswith(codecs.BOM_UTF32_LE) or sample.startswith(
            codecs.BOM_UTF32_BE
        ):
            return "utf-32"
        if sample.startswith(codecs.BOM_UTF16_LE) or sample.startswith(
            codecs.BOM_UTF16_BE
        ):
            return "utf-16"
        if sample.startswith(codecs.BOM_UTF8):
            return "utf-8-sig"
        try:
            codecs.getincrementaldecoder("utf-8")().decode(sample, final=False)
            return "utf-8"
        except UnicodeDecodeError:
            return "cp1252"

    def iter_lines(self) -> Iterator[str]:
        try:
            with self.path.open(
                "r", encoding=self._encoding, errors="replace", newline=None
            ) as handle:
                for raw_line in handle:
                    if raw_line.endswith("\n"):
                        yield raw_line[:-1]
                    else:
                        yield raw_line
        except OSError as exc:
            raise InvalidProgramError(
                f"Impossible de lire le programme {self.path.name} : {exc}"
            ) from exc

    def count_lines(self) -> int:
        if self._encoding in {"utf-8", "utf-8-sig", "cp1252"}:
            count = 0
            previous_ended_cr = False
            last_byte = b""
            try:
                with self.path.open("rb") as handle:
                    while True:
                        chunk = handle.read(1024 * 1024)
                        if not chunk:
                            break
                        lf_count = chunk.count(b"\n")
                        cr_count = chunk.count(b"\r")
                        crlf_count = chunk.count(b"\r\n")
                        if previous_ended_cr and chunk.startswith(b"\n"):
                            lf_count -= 1
                        count += lf_count + cr_count - crlf_count
                        previous_ended_cr = chunk.endswith(b"\r")
                        last_byte = chunk[-1:]
            except OSError as exc:
                raise InvalidProgramError(
                    f"Impossible de lire le programme {self.path.name} : {exc}"
                ) from exc
            if self.size > 0 and last_byte not in (b"\n", b"\r"):
                count += 1
            return count
        return sum(1 for _ in self.iter_lines())

    def read_lines(
        self, start_line: int = 0, limit: int | None = None
    ) -> list[str]:
        start = max(0, start_line)
        if limit is None:
            limit = self.page_size
        if limit <= 0:
            return []
        lines = self.iter_lines()
        return list(islice(lines, start, start + limit))

    def read_page(self, page_index: int) -> list[str]:
        return self.read_lines(max(0, page_index) * self.page_size, self.page_size)

    def find_next_line(
        self,
        query: str,
        start_line: int = 0,
        *,
        wrap: bool = True,
        ignore_case: bool = True,
    ) -> int | None:
        if not query:
            return None
        needle = query.casefold() if ignore_case else query
        start = max(0, start_line)
        for index, line in enumerate(self.iter_lines()):
            if index < start:
                continue
            haystack = line.casefold() if ignore_case else line
            if needle in haystack:
                return index
        if not wrap or start == 0:
            return None
        for index, line in enumerate(self.iter_lines()):
            if index >= start:
                break
            haystack = line.casefold() if ignore_case else line
            if needle in haystack:
                return index
        return None
