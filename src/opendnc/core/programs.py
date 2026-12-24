"""Exploration du NAS et chargement local sécurisé des programmes."""

from __future__ import annotations

import logging
import os
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Iterable

from ..config.paths import AppPaths
from .errors import (
    CopyVerificationError,
    InvalidProgramError,
    ProgramError,
    SourceUnavailableError,
)
from .hashing import copy_stream_and_hash, sha256_file
from .history import HistoryStore, utc_now_iso
from .state import ActiveProgram, StateStore

LOGGER = logging.getLogger(__name__)

MAX_LOAD_CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True)
class NasStatus:
    available: bool
    message: str
    path: str


@dataclass(frozen=True)
class ProgramEntry:
    name: str
    relative_path: str
    size: int
    modified_timestamp: float


class ProgramManager:
    def __init__(
        self,
        paths: AppPaths,
        nas_root: str,
        extensions: Iterable[str],
        *,
        history: HistoryStore | None = None,
        state: StateStore | None = None,
    ) -> None:
        self.paths = paths
        self.history = history or HistoryStore(paths.history_file)
        self.state = state or StateStore(paths.state_file)
        self._load_lock = threading.Lock()
        self._nas_root = ""
        self._extensions: tuple[str, ...] = ()
        self.update_settings(nas_root, extensions)

    def update_settings(self, nas_root: str, extensions: Iterable[str]) -> None:
        self._nas_root = str(nas_root)
        self._extensions = tuple(
            sorted({extension.upper() for extension in extensions})
        )

    @property
    def nas_root(self) -> str:
        return self._nas_root

    @property
    def extensions(self) -> tuple[str, ...]:
        return self._extensions

    def check_nas(self) -> NasStatus:
        root = Path(self._nas_root)
        try:
            if not root.exists():
                return NasStatus(
                    False, f"Chemin NAS introuvable : {root}", str(root)
                )
            if not root.is_dir():
                return NasStatus(
                    False, f"Le chemin NAS n'est pas un dossier : {root}", str(root)
                )
            with os.scandir(root) as iterator:
                next(iterator, None)
            return NasStatus(True, "NAS accessible", str(root))
        except PermissionError:
            return NasStatus(
                False, f"Accès refusé au NAS : {root}", str(root)
            )
        except OSError as exc:
            detail = exc.strerror or str(exc)
            return NasStatus(
                False, f"NAS indisponible ({detail}) : {root}", str(root)
            )

    def _normalize_relative(self, relative_path: str) -> tuple[str, tuple[str, ...]]:
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise InvalidProgramError("Chemin de programme vide")
        if "\x00" in relative_path:
            raise InvalidProgramError("Chemin de programme invalide")
        raw = relative_path.strip().replace("\\", "/")
        if raw.startswith("/") or (
            len(raw) >= 2 and raw[1] == ":" and raw[0].isalpha()
        ):
            raise InvalidProgramError(
                "Le chemin du programme doit être relatif au dossier NAS"
            )
        parts = raw.split("/")
        if any(part in {"", ".", ".."} for part in parts):
            raise InvalidProgramError("Chemin de programme invalide")
        return "/".join(parts), tuple(parts)

    def resolve_source(self, relative_path: str) -> Path:
        normalized, parts = self._normalize_relative(relative_path)
        root = Path(self._nas_root)
        if not root.is_dir():
            raise SourceUnavailableError(f"NAS inaccessible : {root}")
        try:
            root_resolved = root.resolve(strict=True)
            candidate = root.joinpath(*parts)
            candidate_resolved = candidate.resolve(strict=True)
        except FileNotFoundError as exc:
            raise InvalidProgramError(
                f"Programme introuvable : {normalized}"
            ) from exc
        except PermissionError as exc:
            raise SourceUnavailableError(
                f"Accès refusé au programme : {normalized}"
            ) from exc
        except OSError as exc:
            raise SourceUnavailableError(
                f"NAS indisponible pour {normalized} : {exc}"
            ) from exc
        if not candidate_resolved.is_relative_to(root_resolved):
            raise InvalidProgramError(
                "Le chemin demandé sort du dossier NAS autorisé"
            )
        if not candidate_resolved.is_file():
            raise InvalidProgramError(
                f"Le programme n'est pas un fichier : {normalized}"
            )
        extension = candidate_resolved.suffix.upper()
        if extension not in self._extensions:
            raise InvalidProgramError(
                f"Extension non autorisée : {extension or '(aucune)'}"
            )
        return candidate_resolved

    def list_programs(self, search: str | None = None) -> list[ProgramEntry]:
        root = Path(self._nas_root)
        try:
            if not root.exists():
                raise SourceUnavailableError(f"Chemin NAS introuvable : {root}")
            if not root.is_dir():
                raise SourceUnavailableError(
                    f"Le chemin NAS n'est pas un dossier : {root}"
                )
            with os.scandir(root) as iterator:
                next(iterator, None)
        except PermissionError as exc:
            raise SourceUnavailableError(
                f"Accès refusé au NAS : {root}"
            ) from exc
        except OSError as exc:
            if isinstance(exc, SourceUnavailableError):
                raise
            raise SourceUnavailableError(
                f"NAS indisponible ({exc.strerror or exc}) : {root}"
            ) from exc

        entries: list[ProgramEntry] = []
        stack: list[tuple[Path, PurePosixPath]] = [
            (root, PurePosixPath("."))
        ]
        while stack:
            directory, relative_dir = stack.pop()
            try:
                with os.scandir(directory) as iterator:
                    children = list(iterator)
            except PermissionError as exc:
                if directory == root:
                    raise SourceUnavailableError(
                        f"Accès refusé au NAS : {root}"
                    ) from exc
                LOGGER.warning("Sous-dossier NAS ignoré (accès refusé) : %s", directory)
                continue
            except OSError as exc:
                if directory == root:
                    raise SourceUnavailableError(
                        f"NAS indisponible ({exc.strerror or exc}) : {root}"
                    ) from exc
                LOGGER.warning("Sous-dossier NAS ignoré (%s) : %s", exc, directory)
                continue
            for child in children:
                try:
                    if child.is_dir(follow_symlinks=False):
                        stack.append(
                            (Path(child.path), relative_dir / child.name)
                        )
                    elif child.is_file(follow_symlinks=False):
                        suffix = Path(child.name).suffix.upper()
                        if suffix not in self._extensions:
                            continue
                        stat = child.stat(follow_symlinks=False)
                        entries.append(
                            ProgramEntry(
                                name=child.name,
                                relative_path=(relative_dir / child.name).as_posix(),
                                size=stat.st_size,
                                modified_timestamp=stat.st_mtime,
                            )
                        )
                except OSError:
                    LOGGER.warning("Entrée NAS ignorée : %s", child.path)
                    continue

        entries.sort(key=lambda entry: entry.relative_path.casefold())
        if search and search.strip():
            query = search.strip().casefold()
            entries = [
                entry
                for entry in entries
                if query in entry.relative_path.casefold()
            ]
        return entries

    def load_program(self, relative_path: str) -> ActiveProgram:
        with self._load_lock:
            temp_path: Path | None = None
            try:
                normalized, parts = self._normalize_relative(relative_path)
                source = self.resolve_source(normalized)
                self.paths.ensure_data_dirs()
                try:
                    source_stat = source.stat()
                except OSError as exc:
                    raise SourceUnavailableError(
                        f"Impossible de lire les informations de {normalized} : {exc}"
                    ) from exc
                if source_stat.st_size <= 0:
                    raise InvalidProgramError(
                        f"Le programme {normalized} est vide"
                    )

                fd, temp_name = tempfile.mkstemp(
                    prefix="opendnc-",
                    suffix=".part",
                    dir=str(self.paths.temp_dir),
                )
                os.close(fd)
                temp_path = Path(temp_name)

                source_hash, written = copy_stream_and_hash(
                    source, temp_path, MAX_LOAD_CHUNK_SIZE
                )
                copy_hash = sha256_file(temp_path, MAX_LOAD_CHUNK_SIZE)
                if source_hash != copy_hash:
                    raise CopyVerificationError(
                        "Échec de vérification SHA-256 : la copie ne correspond "
                        "pas à la source"
                    )
                if written != temp_path.stat().st_size:
                    raise CopyVerificationError(
                        "Échec de vérification : taille de copie incohérente"
                    )
                try:
                    after_stat = source.stat()
                except OSError as exc:
                    raise SourceUnavailableError(
                        f"Impossible de vérifier la source après copie : {exc}"
                    ) from exc
                if (
                    after_stat.st_size != source_stat.st_size
                    or after_stat.st_mtime_ns != source_stat.st_mtime_ns
                ):
                    raise CopyVerificationError(
                        "Le fichier source a été modifié pendant la copie"
                    )

                destination = self.paths.programs_dir.joinpath(*parts)
                destination.parent.mkdir(parents=True, exist_ok=True)
                backup_path: Path | None = None
                if destination.exists():
                    fd_backup, backup_name = tempfile.mkstemp(
                        prefix=".opendnc-old-",
                        suffix=".bak",
                        dir=str(destination.parent),
                    )
                    os.close(fd_backup)
                    backup_path = Path(backup_name)
                    try:
                        os.replace(destination, backup_path)
                    except OSError:
                        backup_path.unlink(missing_ok=True)
                        backup_path = None
                        raise
                try:
                    os.replace(temp_path, destination)
                    temp_path = None
                except OSError:
                    if backup_path is not None:
                        try:
                            os.replace(backup_path, destination)
                        except OSError:
                            LOGGER.exception(
                                "Restauration impossible du fichier local %s",
                                destination,
                            )
                    raise

                active = ActiveProgram(
                    name=destination.name,
                    relative_path=normalized,
                    source_path=str(source),
                    local_path=str(destination),
                    sha256=source_hash,
                    size=written,
                    loaded_at=utc_now_iso(),
                )
                try:
                    self.state.save_active(active)
                except Exception:
                    if backup_path is not None:
                        try:
                            os.replace(backup_path, destination)
                        except OSError:
                            LOGGER.exception(
                                "Restauration impossible du fichier local %s",
                                destination,
                            )
                    else:
                        try:
                            destination.unlink(missing_ok=True)
                        except OSError:
                            LOGGER.exception(
                                "Suppression impossible du fichier local %s",
                                destination,
                            )
                    raise
                if backup_path is not None:
                    try:
                        backup_path.unlink(missing_ok=True)
                    except OSError:
                        LOGGER.warning(
                            "Impossible de supprimer la sauvegarde locale %s",
                            backup_path,
                        )
                self.history.record(
                    "load_success",
                    program=normalized,
                    source_path=str(source),
                    sha256=source_hash,
                    size=written,
                )
                LOGGER.info(
                    "Programme chargé : %s (SHA-256 %s, %d octets)",
                    normalized,
                    source_hash,
                    written,
                )
                return active
            except ProgramError as exc:
                self._cleanup_temp(temp_path)
                self._record_failure(relative_path, str(exc))
                LOGGER.error("Échec du chargement de %s : %s", relative_path, exc)
                raise
            except OSError as exc:
                self._cleanup_temp(temp_path)
                error = ProgramError(
                    f"Échec du chargement de {relative_path} : {exc}"
                )
                self._record_failure(relative_path, str(error))
                LOGGER.error("Échec du chargement de %s : %s", relative_path, exc)
                raise error from exc

    @staticmethod
    def _cleanup_temp(temp_path: Path | None) -> None:
        if temp_path is None:
            return
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            LOGGER.warning("Impossible de supprimer le temporaire %s", temp_path)

    def _record_failure(self, program: str, message: str) -> None:
        try:
            self.history.record(
                "load_failed", program=str(program), message=message
            )
        except Exception:
            LOGGER.exception("Impossible d'enregistrer l'échec dans l'historique")

    def active_program(self) -> ActiveProgram | None:
        return self.state.load_active()
