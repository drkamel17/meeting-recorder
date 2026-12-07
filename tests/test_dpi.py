"""Tests unitaires de src.dpi (declaration de sensibilisation DPI).

Hermetiques : la chaine de replis est testee en patchant les bascules
``_set_context`` / ``_set_shcore_awareness`` / ``_set_user32_awareness``
et ``get_dpi_awareness`` ; le seul appel « reel » n'est qu'une fumee de
sanity sur les valeurs possibles.
"""
import unittest
from unittest import mock

from src import dpi

KNOWN = {"per-monitor-v2", "per-monitor", "system", "unaware", "unknown"}


class TestGetDpiAwareness(unittest.TestCase):
    def test_returns_known_value(self):
        self.assertIn(dpi.get_dpi_awareness(), KNOWN)

    def test_unknown_when_shcore_missing(self):
        fake_ctypes = mock.Mock()
        fake_ctypes.windll.shcore.GetProcessDpiAwarenessContext.side_effect = (
            AttributeError("shcore indisponible")
        )
        with mock.patch.object(dpi, "ctypes", fake_ctypes):
            self.assertEqual(dpi.get_dpi_awareness(), "unknown")


class TestEnableDpiAwareness(unittest.TestCase):
    def test_real_call_returns_known_value(self):
        # Sans patch : le processus de test recoit une sensibilisation ;
        # inoffensif (aucune interface ni clic dans ce processus).
        self.assertIn(dpi.enable_dpi_awareness(), KNOWN)

    def test_noop_when_already_per_monitor_v2(self):
        with mock.patch.object(dpi, "get_dpi_awareness", return_value="per-monitor-v2"), \
                mock.patch.object(dpi, "_set_context") as set_ctx, \
                mock.patch.object(dpi, "_set_shcore_awareness") as set_sh, \
                mock.patch.object(dpi, "_set_user32_awareness") as set_u32:
            self.assertEqual(dpi.enable_dpi_awareness(), "per-monitor-v2")
            set_ctx.assert_not_called()
            set_sh.assert_not_called()
            set_u32.assert_not_called()

    def test_noop_when_already_per_monitor(self):
        with mock.patch.object(dpi, "get_dpi_awareness", return_value="per-monitor"), \
                mock.patch.object(dpi, "_set_context") as set_ctx:
            self.assertEqual(dpi.enable_dpi_awareness(), "per-monitor")
            set_ctx.assert_not_called()

    def test_per_monitor_v2_preferred(self):
        with mock.patch.object(dpi, "get_dpi_awareness", return_value="unaware"), \
                mock.patch.object(dpi, "_set_context", return_value=True) as set_ctx, \
                mock.patch.object(dpi, "_set_shcore_awareness") as set_sh, \
                mock.patch.object(dpi, "_set_user32_awareness") as set_u32:
            self.assertEqual(dpi.enable_dpi_awareness(), "per-monitor-v2")
            set_ctx.assert_called_once_with(dpi._CONTEXT_PER_MONITOR_AWARE_V2)
            set_sh.assert_not_called()
            set_u32.assert_not_called()

    def test_falls_back_to_per_monitor(self):
        levels = []

        def fake_set_shcore(level):
            levels.append(level)
            return level == dpi._AWARENESS_PER_MONITOR_AWARE

        with mock.patch.object(dpi, "get_dpi_awareness", return_value="unaware"), \
                mock.patch.object(dpi, "_set_context", return_value=False), \
                mock.patch.object(dpi, "_set_shcore_awareness", side_effect=fake_set_shcore), \
                mock.patch.object(dpi, "_set_user32_awareness") as set_u32:
            self.assertEqual(dpi.enable_dpi_awareness(), "per-monitor")
            self.assertEqual(levels, [dpi._AWARENESS_PER_MONITOR_AWARE])
            set_u32.assert_not_called()

    def test_falls_back_to_system(self):
        levels = []

        def fake_set_shcore(level):
            levels.append(level)
            return level == dpi._AWARENESS_SYSTEM_AWARE

        with mock.patch.object(dpi, "get_dpi_awareness", return_value="unaware"), \
                mock.patch.object(dpi, "_set_context", return_value=False), \
                mock.patch.object(dpi, "_set_shcore_awareness", side_effect=fake_set_shcore), \
                mock.patch.object(dpi, "_set_user32_awareness") as set_u32:
            self.assertEqual(dpi.enable_dpi_awareness(), "system")
            # D'abord le niveau per-monitor, puis le niveau systeme.
            self.assertEqual(levels,
                            [dpi._AWARENESS_PER_MONITOR_AWARE, dpi._AWARENESS_SYSTEM_AWARE])
            set_u32.assert_not_called()

    def test_last_resort_user32(self):
        with mock.patch.object(dpi, "get_dpi_awareness", return_value="unaware"), \
                mock.patch.object(dpi, "_set_context", return_value=False), \
                mock.patch.object(dpi, "_set_shcore_awareness", return_value=False), \
                mock.patch.object(dpi, "_set_user32_awareness", return_value=True) as set_u32:
            self.assertEqual(dpi.enable_dpi_awareness(), "system")
            set_u32.assert_called_once_with()

    def test_all_fail_returns_current_state(self):
        with mock.patch.object(dpi, "get_dpi_awareness", return_value="unaware"), \
                mock.patch.object(dpi, "_set_context", return_value=False), \
                mock.patch.object(dpi, "_set_shcore_awareness", return_value=False), \
                mock.patch.object(dpi, "_set_user32_awareness", return_value=False):
            self.assertEqual(dpi.enable_dpi_awareness(), "unaware")

    def test_all_fail_unknown_state(self):
        with mock.patch.object(dpi, "get_dpi_awareness", return_value="unknown"), \
                mock.patch.object(dpi, "_set_context", return_value=False), \
                mock.patch.object(dpi, "_set_shcore_awareness", return_value=False), \
                mock.patch.object(dpi, "_set_user32_awareness", return_value=False):
            self.assertEqual(dpi.enable_dpi_awareness(), "unknown")


if __name__ == "__main__":
    unittest.main()
