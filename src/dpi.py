"""Déclaration de sensibilisation DPI du processus (DPI awareness).

Les clics pywinauto s'expriment en coordonnées physiques de l'écran. Un
processus « DPI-unaware » se voit appliquer une virtualisation d'échelle
par Windows : sur un moniteur en 125 % / 150 %, les clics atterriraient
décalés. Qt (PySide6) est lui-même per-écran, mais le mode sans interface
(``--run-meeting-headless``) et le serveur de contrôle à distance
passent par ce chemin avant toute création de fenêtre : on déclare donc
la sensibilisation dès l'entrée de ``main.py``, avant tout le reste.

Aucune dépendance externe : seules les API Win32 ``shcore`` / ``user32``
sont utilisées, avec repli progressif pour les systèmes plus anciens.
"""
from __future__ import annotations

import ctypes
import logging

logger = logging.getLogger("ZoomAutoRecorder")

# Valeurs DPI_AWARENESS_CONTEXT (shcore, Windows 10 1703+).
_CONTEXT_PER_MONITOR_AWARE_V2 = -4
_CONTEXT_PER_MONITOR_AWARE = -3
_CONTEXT_SYSTEM_AWARE = -2
_CONTEXT_UNAWARE = -1
_CONTEXT_INVALID = -5

_CONTEXT_NAMES = {
    _CONTEXT_PER_MONITOR_AWARE_V2: "per-monitor-v2",
    _CONTEXT_PER_MONITOR_AWARE: "per-monitor",
    _CONTEXT_SYSTEM_AWARE: "system",
    _CONTEXT_UNAWARE: "unaware",
}

# Niveaux DPI_AWARENESS pour SetProcessDpiAwareness (shcore, Win 10 1607+).
_AWARENESS_PER_MONITOR_AWARE = 2
_AWARENESS_SYSTEM_AWARE = 1


def get_dpi_awareness() -> str:
    """Lit le niveau de sensibilisation DPI effectivement en vigueur.

    Retourne « per-monitor-v2 », « per-monitor », « system », « unaware »
    ou « unknown » (API indisponibles, par ex. non-Windows).

    L'API contextuelle (``GetProcessDpiAwarenessContext``, Win 10 1703+)
    est lue d'abord ; si elle est absente ou renvoie une valeur hors
    carte (niveau fixé par l'API 1607), on lit l'état réel via
    ``GetProcessDpiAwareness`` (Win 10 1607+).
    """
    try:
        ctx = ctypes.windll.shcore.GetProcessDpiAwarenessContext()
    except Exception:
        ctx = None
    if ctx is not None:
        name = _CONTEXT_NAMES.get(ctx)
        if name:
            return name
    try:
        shcore = ctypes.windll.shcore
        shcore.GetProcessDpiAwareness.argtypes = [
            ctypes.c_ulong, ctypes.POINTER(ctypes.c_int)
        ]
        shcore.GetProcessDpiAwareness.restype = ctypes.c_int
        value = ctypes.c_int()
        if shcore.GetProcessDpiAwareness(0, ctypes.byref(value)) == 0:
            return {0: "unaware", 1: "system", 2: "per-monitor"}.get(
                value.value, "unknown"
            )
    except Exception:
        pass
    return "unknown"


def _set_context(context: int) -> bool:
    """Tente ``SetProcessDpiAwarenessContext`` ; vrai si le contexte est accepté.

    L'API renvoie le contexte *précédent* en cas de succès, ou
    ``DPI_AWARENESS_CONTEXT_INVALID`` s'il y a eu une erreur
    (par ex. le niveau est déjà figé sur une autre valeur).
    """
    try:
        shcore = ctypes.windll.shcore
        shcore.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_int]
        shcore.SetProcessDpiAwarenessContext.restype = ctypes.c_int
        previous = shcore.SetProcessDpiAwarenessContext(context)
        return previous != _CONTEXT_INVALID
    except Exception:
        return False


def _set_shcore_awareness(level: int) -> bool:
    """Tente ``SetProcessDpiAwareness`` (Win 10 1607+) ; vrai si succès."""
    try:
        shcore = ctypes.windll.shcore
        shcore.SetProcessDpiAwareness.argtypes = [ctypes.c_int]
        shcore.SetProcessDpiAwareness.restype = ctypes.c_int
        return shcore.SetProcessDpiAwareness(level) == 0
    except Exception:
        return False


def _set_user32_awareness() -> bool:
    """Dernier repli : ``SetProcessDPIAware`` (user32, XP+)."""
    try:
        user32 = ctypes.windll.user32
        user32.SetProcessDPIAware.argtypes = []
        user32.SetProcessDPIAware.restype = ctypes.c_int
        return user32.SetProcessDPIAware() != 0
    except Exception:
        return False


def enable_dpi_awareness() -> str:
    """Déclare la sensibilisation « per-monitor v2 » avec replis progressifs.

    À appeler **avant** toute création de fenêtre (Qt) ou clic
    (pywinauto). Si le processus est déjà sensibilisé au niveau
    souhaité, c'est un no-op. Retourne le niveau atteint :
    « per-monitor-v2 », « per-monitor », « system », ou l'état actuel
    du processus si aucun repli n'a abouti.
    """
    current = get_dpi_awareness()
    if current in ("per-monitor-v2", "per-monitor"):
        return current
    if _set_context(_CONTEXT_PER_MONITOR_AWARE_V2):
        logger.info("DPI : sensibilisation per-monitor v2 activée.")
        return "per-monitor-v2"
    if _set_shcore_awareness(_AWARENESS_PER_MONITOR_AWARE):
        logger.info("DPI : sensibilisation per-monitor activée.")
        return "per-monitor"
    if _set_shcore_awareness(_AWARENESS_SYSTEM_AWARE):
        logger.info("DPI : sensibilisation système activée.")
        return "system"
    if _set_user32_awareness():
        logger.info("DPI : sensibilisation système activée (repli user32).")
        return "system"
    logger.warning(
        "DPI : aucune sensibilisation activable (état actuel : %s).", current
    )
    return current
