"""Erreurs applicatives OpenDNC."""


class OpenDNCError(Exception):
    """Erreur de base du logiciel."""


class ConfigError(OpenDNCError):
    """Configuration machine invalide ou incompatible."""


class ProgramError(OpenDNCError):
    """Erreur de gestion d'un programme."""


class SourceUnavailableError(ProgramError):
    """Source NAS inaccessible."""


class InvalidProgramError(ProgramError):
    """Programme invalide ou non autorisé."""


class CopyVerificationError(ProgramError):
    """La copie locale ne correspond pas à la source."""
