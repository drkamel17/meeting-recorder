"""Tests unitaires de la garde de popups : normalisation des libelles
et reconnaissance des boutons de validation (src.automation).

Sans interface ni UIA reel : les boutons sont des doubles en Python.
"""
import unittest

from src import automation
from src.automation import ZoomAutomation, _norm_label


class TestNormLabel(unittest.TestCase):
    def test_minuscules_et_marges(self):
        self.assertEqual(_norm_label("   OUI  "), "oui")

    def test_ponctuation_finale_ignoree(self):
        self.assertEqual(_norm_label("D'accord !"), "d'accord")
        self.assertEqual(_norm_label("Got it?"), "got it")
        self.assertEqual(_norm_label("Continue."), "continue")

    def test_accents_supprimes(self):
        self.assertEqual(_norm_label("D'accord"), "d'accord")  # controle
        self.assertEqual(_norm_label("Accepter !"), "accepter")

    def test_apostrophe_typographique(self):
        # U+2019 (') et U+02BC (´) sont ramenées a l'ASCII '.
        self.assertEqual(_norm_label("D\u2019accord"), "d'accord")
        self.assertEqual(_norm_label("D\u02bcaccord"), "d'accord")

    def test_espace_insécable_reduit(self):
        # NFKD : U+00A0 -> espace ordinaire ; les doubles espaces se réduisent.
        self.assertEqual(_norm_label("Got\u00a0  it"), "got it")

    def test_vide(self):
        self.assertEqual(_norm_label(""), "")
        self.assertEqual(_norm_label(None), "")


class _FakeInfo:
    def __init__(self, control_type):
        self.control_type = control_type


class _FakeParent:
    def __init__(self, control_type="Pane"):
        self.element_info = _FakeInfo(control_type)


class _FakeBtn:
    """Double d'un controle UIA : window_text() + parent()."""

    def __init__(self, text, parent_control_type="Pane"):
        self._text = text
        self._parent = _FakeParent(parent_control_type)

    def window_text(self):
        return self._text

    def parent(self):
        return self._parent


class TestGuardButtonIsValidation(unittest.TestCase):
    def _is_validation(self, text, parent="Pane"):
        return ZoomAutomation._guard_button_is_validation(_FakeBtn(text, parent))

    def test_libelles_classiques(self):
        for label in ("OK", "D'accord", "Oui", "Yes", "Got it", "Continuer"):
            self.assertTrue(self._is_validation(label), label)

    def test_libelles_etendus(self):
        for label in ("Okay", "Accepter", "Accept", "Agree", "Understood", "Compris"):
            self.assertTrue(self._is_validation(label), label)

    def test_variants_typographiques(self):
        self.assertTrue(self._is_validation("D\u2019Accord !"))
        # « O.K. » n'est PAS normalise en « ok » (le point interne reste) :
        # on ne clique que sur un libelle de la liste, pas sur un proche.
        self.assertFalse(self._is_validation("O.K."))

    def test_libelle_inconnu_rejete(self):
        self.assertFalse(self._is_validation("Supprimer"))
        self.assertFalse(self._is_validation("Enregistrer"))
        self.assertFalse(self._is_validation(""))

    def test_bouton_de_barre_de_titre_rejete(self):
        # Même un « OK » dans une TitleBar ne doit jamais être cliqué.
        self.assertFalse(self._is_validation("OK", parent="TitleBar"))

    def test_libelles_dans_la_liste(self):
        # Tous les libelles de la liste sont acceptés par le prédicat.
        for label in ZoomAutomation._GUARD_OK_LABELS:
            self.assertTrue(self._is_validation(label), label)


if __name__ == "__main__":
    unittest.main()
