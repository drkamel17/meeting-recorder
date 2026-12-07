"""Notifications Telegram (canal optionnel, standard library uniquement).

L'API Bot de Telegram est appelée via ``urllib`` : aucune dépendance
tiers à embarquer dans l'EXE portable. L'envoi est « warning-only » :
les fonctions de ce module ne lèvent jamais d'exception vers l'appelant
et ne bloquent jamais l'enregistrement en cours.
"""

import json
import logging
import urllib.error
import urllib.parse
import urllib.request

from src.settings import (
    get_telegram_bot_token,
    get_telegram_chat_ids,
    get_telegram_enabled,
)

logger = logging.getLogger("ZoomAutoRecorder")

API_BASE = "https://api.telegram.org"
DEFAULT_TIMEOUT = 15
# Limite dure de Telegram : 4096 unités UTF-16 par message.
MAX_MESSAGE_LENGTH = 4096
# Plafond de sécurité sur le nombre de conversations (typo dans le
# réglage, identifiants dupliqués, etc.).
MAX_CHAT_IDS = 10


def normalize_chat_ids(raw) -> list:
    """Accepte une chaîne (virgules/points-virgules) ou une liste d'ID."""
    if isinstance(raw, (list, tuple, set)):
        items = [str(item) for item in raw]
    else:
        items = str(raw or "").replace(";", ",").replace("\n", ",").split(",")
    out: list = []
    seen: set = set()
    for item in items:
        item = item.strip()
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out[:MAX_CHAT_IDS]


def build_send_url(bot_token: str) -> str:
    return f"{API_BASE}/bot{str(bot_token or '').strip()}/sendMessage"


def build_message(event: str, meeting_name: str, detail: str = "") -> str:
    """Compose le court message de notification (borné à la limite de
    Telegram)."""
    icons = {
        "started": "▶️",
        "completed": "✅",
        "failed": "⚠️",
        "test": "🔔",
    }
    labels = {
        "started": "Enregistrement démarré",
        "completed": "Enregistrement terminé",
        "failed": "Échec de l'enregistrement",
        "test": "Test de connexion",
    }
    icon = icons.get(event, "🔔")
    label = labels.get(event, event)
    name = str(meeting_name or "réunion inconnue").strip()[:200]
    lines = [f"{icon} {label} — {name}"]
    if detail:
        lines.append(str(detail).strip()[:500])
    return "\n".join(lines)[:MAX_MESSAGE_LENGTH]


def _post(url: str, payload: dict, timeout: float) -> tuple:
    """POST JSON. Retourne ``(ok, description)`` ; ne lève jamais."""
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8", "replace") or "{}")
        if body.get("ok"):
            return True, "envoyé"
        return False, f"erreur API : {body.get('description', 'inconnue')}"
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}"
    except Exception as e:
        return False, str(e)


def send_to_chats(bot_token, chat_ids, text: str,
                  timeout: float = DEFAULT_TIMEOUT) -> list:
    """Envoie ``text`` à chaque conversation. Retourne la liste des
    résultats ``(chat_id, ok, info)`` (jamais d'exception)."""
    results = []
    url = build_send_url(bot_token)
    for chat_id in chat_ids:
        ok, info = _post(url, {"chat_id": chat_id, "text": text}, timeout)
        results.append((str(chat_id), ok, info))
        if ok:
            logger.info("Telegram : notification envoyée vers %s.", chat_id)
        else:
            logger.warning("Telegram : envoi vers %s impossible : %s.", chat_id, info)
    return results


def test_connection(bot_token, chat_ids,
                    timeout: float = DEFAULT_TIMEOUT) -> tuple:
    """Valide le jeton (``getMe``) puis envoie un message de test à la
    première conversation. Retourne ``(ok, message)``."""
    if not bot_token:
        return False, "Jeton du bot manquant."
    chat_ids = normalize_chat_ids(chat_ids)
    if not chat_ids:
        return False, "Aucun identifiant de conversation renseigné."
    url = f"{API_BASE}/bot{str(bot_token).strip()}/getMe"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8", "replace") or "{}")
        if not body.get("ok"):
            return False, f"Jeton refusé par l'API : {body.get('description', 'inconnue')}"
        bot_name = (body.get("result") or {}).get("first_name", "bot")
    except Exception as e:
        return False, f"Jeton invalide ou API injoignable : {e}"
    first = send_to_chats(
        bot_token, [chat_ids[0]], build_message("test", "Zoom Auto Recorder"), timeout,
    )
    ok, info = first[0]
    if not ok:
        return False, (
            f"Jeton accepté (@{bot_name}) mais envoi vers {chat_ids[0]} "
            f"impossible : {info}"
        )
    return True, f"Connexion réussie (@{bot_name}) — message de test envoyé vers {chat_ids[0]}."


def notify_event(event: str, meeting_name: str, detail: str = "",
                 timeout: float = DEFAULT_TIMEOUT) -> bool:
    """Envoie une notification si Telegram est activé. Ne lève jamais.

    Retourne ``True`` si au moins un envoi a réussi (ou si la fonction est
    désactivée : rien à faire ne compte pas comme une erreur).
    """
    if not get_telegram_enabled():
        return True
    bot_token = get_telegram_bot_token()
    chat_ids = normalize_chat_ids(get_telegram_chat_ids())
    if not bot_token or not chat_ids:
        logger.warning(
            "Telegram activé mais non configuré (jeton du bot ou "
            "identifiant de conversation manquant)."
        )
        return False
    text = build_message(event, meeting_name, detail)
    results = send_to_chats(bot_token, chat_ids, text, timeout)
    return any(ok for _, ok, _ in results)
