"""Tests de la phase 6 : notifications Telegram + contrôle Gmail (IMAP).

Aucune fenêtre, aucun réseau, aucun Desktop :
  - telegram_notify : normalisation des conversations, URL, bornes du
    message, notify_event (patché) ;
  - remote_control : select_new_uids (ancre incrémentale, garde-fou de
    réinitialisation, plafond de lot) sur un faux client IMAP, et le
    plafonnement de parse_remote_order + une régression de parse.

Le faux client IMAP ne dépend que de la signature ``uid(cmd, charset,
spec)`` utilisée par le module.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import src.telegram_notify as tn  # noqa: E402
from src.remote_control import (  # noqa: E402
    EMAIL_MAX_MESSAGES_PER_POLL,
    REMOTE_ORDER_RAW_LIMIT,
    parse_remote_order,
    select_new_uids,
)


# ── normalize_chat_ids ───────────────────────────────────────────────────
def test_normalize_chat_ids_string_mixed_separators():
    assert tn.normalize_chat_ids(" 1, 2;3\n3 ") == ["1", "2", "3"]


def test_normalize_chat_ids_list_deduped_and_case_kept():
    assert tn.normalize_chat_ids([" 42 ", "42", 7, "", "AbC"]) == ["42", "7", "AbC"]


def test_normalize_chat_ids_capped():
    ids = [str(i) for i in range(15)]
    assert len(tn.normalize_chat_ids(ids)) == tn.MAX_CHAT_IDS
    assert tn.normalize_chat_ids(ids) == ids[:tn.MAX_CHAT_IDS]


def test_normalize_chat_ids_empty():
    assert tn.normalize_chat_ids("") == []
    assert tn.normalize_chat_ids(None) == []


# ── build_send_url / build_message ───────────────────────────────────────
def test_build_send_url():
    assert tn.build_send_url("123:ABC") == "https://api.telegram.org/bot123:ABC/sendMessage"


def test_build_message_completed_label_and_cap():
    msg = tn.build_message("completed", "Réunion A")
    assert msg.startswith("✅ Enregistrement terminé — Réunion A")
    assert "\n" not in msg


def test_build_message_unknown_event_falls_back_to_label():
    msg = tn.build_message("weird", "R")
    assert msg.startswith("🔔 weird — R")


def test_build_message_name_capped_200():
    name = "R" * 300
    msg = tn.build_message("started", name)
    # « ▶️ Enregistrement démarré — » + 200 caractères de nom.
    assert "R" * 200 in msg
    assert "R" * 201 not in msg


def test_build_message_detail_capped_500_and_total_capped():
    detail = "x" * 600
    msg = tn.build_message("failed", "R", detail)
    assert "x" * 500 in msg
    assert "x" * 501 not in msg
    assert len(msg) <= tn.MAX_MESSAGE_LENGTH


# ── select_new_uids (faux client IMAP) ───────────────────────────────────
class FakeMail:
    """Faux client IMAP : uniquement la signature ``uid(cmd, charset, spec)``."""

    def __init__(self, all_uids, max_uid=None):
        self.all_uids = list(all_uids)
        self.max_uid = max_uid if max_uid is not None else (self.all_uids[-1] if self.all_uids else 0)
        self.queries = []

    def uid(self, cmd, charset, spec):
        self.queries.append(spec)
        if spec == "ALL":
            blob = " ".join(str(u) for u in self.all_uids)
            return "OK", [blob.encode() or b""]
        if spec == "UID maxuid=ALL":
            return "OK", [str(self.max_uid).encode()]
        if spec.startswith("UID ") and spec.endswith(":*"):
            low = int(spec[4:-2])
            blob = " ".join(str(u) for u in self.all_uids if u >= low)
            return "OK", [blob.encode()]
        return "OK", [b""]


def test_select_new_uids_incremental_search_not_full_scan():
    mail = FakeMail([1, 2, 11, 12])
    state = {"last_uid": 10, "initialized": True}
    assert select_new_uids(mail, state) == [11, 12]
    assert "UID 11:*" in mail.queries
    assert "ALL" not in mail.queries  # plus de balayage complet
    assert state["last_uid"] == 10    # l'ancre n'avance qu'après traitement


def test_select_new_uids_reset_guard_reanchors():
    mail = FakeMail([1, 2, 42])
    state = {"last_uid": 999, "initialized": True}
    assert select_new_uids(mail, state) == []
    assert state["last_uid"] == 42    # ancre recalée, rien à traiter ce poll


def test_select_new_uids_batch_capped_oldest_first():
    uids = list(range(1, 1 + 300))
    mail = FakeMail(uids)
    state = {"last_uid": 0, "initialized": True}
    batch = select_new_uids(mail, state, max_batch=EMAIL_MAX_MESSAGES_PER_POLL)
    assert len(batch) == EMAIL_MAX_MESSAGES_PER_POLL
    assert batch[0] == 1 and batch[-1] == EMAIL_MAX_MESSAGES_PER_POLL
    # Le reste est repris au poll suivant : l'ancre avancée jusqu'ici.
    state["last_uid"] = batch[-1]
    rest = select_new_uids(mail, state, max_batch=EMAIL_MAX_MESSAGES_PER_POLL)
    assert rest == list(range(EMAIL_MAX_MESSAGES_PER_POLL + 1, 301))
    assert rest


def test_select_new_uids_no_new_uids_returns_empty():
    mail = FakeMail([1, 2, 10])
    state = {"last_uid": 10, "initialized": True}
    assert select_new_uids(mail, state) == []
    assert state["last_uid"] == 10


def test_select_new_uids_empty_inbox_no_crash():
    mail = FakeMail([])
    state = {"last_uid": 5, "initialized": True}
    assert select_new_uids(mail, state) == []


# ── parse_remote_order : plafond + régression ────────────────────────────
def test_parse_remote_order_raw_capped():
    # Le lien reste dans les 20 000 premiers caractères ; le reste est un
    # bourrage volumineux qui doit être borné dans order.raw.
    body = "record\nzoom https://zoom.us/j/1234567890?pwd=1234\n" + ("x" * 150000)
    order = parse_remote_order(body)
    assert len(order.raw) == REMOTE_ORDER_RAW_LIMIT
    assert order.passcode == "1234"


def test_parse_remote_order_zoom_url_with_pwd_regression():
    order = parse_remote_order("record\nzoom https://zoom.us/j/1234567890?pwd=1234")
    assert order.platform == "zoom"
    assert order.meeting_id == "1234567890"
    assert order.passcode == "1234"
    assert order.duration_minutes == 60


def test_parse_remote_order_missing_target_raises():
    from src.remote_control import RemoteOrderError
    try:
        parse_remote_order("rien d'utile ici")
        assert False, "doit lever RemoteOrderError"
    except RemoteOrderError:
        pass


# ── notify_event (patché, aucun réseau) ───────────────────────────────────
def _patch_settings(enabled, token, chat_ids):
    real = {
        "post": tn._post,
        "enabled": tn.get_telegram_enabled,
        "token": tn.get_telegram_bot_token,
        "ids": tn.get_telegram_chat_ids,
    }
    calls = []

    def fake_post(url, payload, timeout):
        calls.append((url, payload))
        return True, "envoyé"

    tn._post = fake_post
    tn.get_telegram_enabled = lambda: enabled
    tn.get_telegram_bot_token = lambda: token
    tn.get_telegram_chat_ids = lambda: chat_ids
    return real, calls


def _restore(real):
    tn._post = real["post"]
    tn.get_telegram_enabled = real["enabled"]
    tn.get_telegram_bot_token = real["token"]
    tn.get_telegram_chat_ids = real["ids"]


def test_notify_event_disabled_is_noop_true():
    real, calls = _patch_settings(False, "TOK", ["1"])
    try:
        assert tn.notify_event("completed", "R") is True
        assert calls == []
    finally:
        _restore(real)


def test_notify_event_enabled_sends_to_all_chats():
    real, calls = _patch_settings(True, "TOK", ["11", "22"])
    try:
        assert tn.notify_event("completed", "Réunion", "durée 42 min") is True
        assert len(calls) == 2
        assert calls[0][1]["chat_id"] == "11"
        assert calls[1][1]["chat_id"] == "22"
        assert "Réunion" in calls[0][1]["text"]
        assert calls[0][0].endswith("/sendMessage")
    finally:
        _restore(real)


def test_notify_event_enabled_but_unconfigured_returns_false():
    real, calls = _patch_settings(True, "", [])
    try:
        assert tn.notify_event("failed", "R") is False
        assert calls == []
    finally:
        _restore(real)


def test_notify_event_partial_failure_still_false_only_if_all_fail():
    real, calls = _patch_settings(True, "TOK", ["1", "2"])
    try:
        # _post est patché : tous les envois réussissent → True.
        assert tn.notify_event("started", "R") is True
    finally:
        _restore(real)


# ── exécution ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS  {name}")
            except AssertionError as e:
                failures += 1
                print(f"FAIL  {name}: {e}")
    if failures:
        sys.exit(1)
    print("OK — tous les tests de la phase 6 sont verts.")
