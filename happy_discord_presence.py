"""
H.A.P.P.Y. — Discord Rich Presence
----------------------------------
Affiche H.A.P.P.Y. sur le profil Discord du propriétaire lorsque l'application
locale est lancée. Ce module ne crée PAS de bot Discord et ne permet pas
d'utiliser H.A.P.P.Y. depuis Discord.

Installation :
    pip install pypresence

Configuration :
    Remplace APPLICATION_ID par l'Application ID de ton application
    H.A.P.P.Y. dans le Discord Developer Portal.

Image :
    Dans Developer Portal > Rich Presence > Art Assets, ajoute happy.png.
    Mets comme nom d'asset : happy_logo (ou adapte LARGE_IMAGE ci-dessous).

Intégration minimale dans le point d'entrée de Happy :
    from happy_discord_presence import HappyDiscordPresence

    discord_presence = HappyDiscordPresence()
    discord_presence.start()

    # À la fermeture de Happy :
    discord_presence.stop()

Pour une application Tkinter, appelle discord_presence.stop() dans ta fonction
de fermeture (WM_DELETE_WINDOW), avant root.destroy().
"""

from __future__ import annotations

import logging
import time
from typing import Optional

try:
    from pypresence import Presence
except ImportError:
    Presence = None  # type: ignore[assignment,misc]


# ---- À CONFIGURER ---------------------------------------------------------

APPLICATION_ID = "1583878872460689583"
LARGE_IMAGE = "happy_logo"  # Nom exact de l'asset dans Rich Presence > Art Assets
LARGE_TEXT = "H.A.P.P.Y. — Assistant personnel"
DETAILS = "Assistant personnel intelligent"
STATE = "En fonctionnement"

# --------------------------------------------------------------------------

logger = logging.getLogger("happy.discord_presence")


class HappyDiscordPresence:
    """Gère la présence Discord locale de H.A.P.P.Y."""

    def __init__(self) -> None:
        self._rpc: Optional[Presence] = None
        self._started_at = int(time.time())
        self._connected = False

    def start(self) -> bool:
        """
        Démarre la présence Discord.
        Retourne False si Discord Desktop n'est pas ouvert, si la configuration
        est incomplète ou si pypresence n'est pas installé.
        """
        if self._connected:
            return True

        if Presence is None:
            logger.warning(
                "Discord Rich Presence désactivée : installe pypresence "
                "avec 'pip install pypresence'."
            )
            return False

        if not APPLICATION_ID.isdigit():
            logger.warning(
                "Discord Rich Presence non configurée : renseigne APPLICATION_ID "
                "dans happy_discord_presence.py."
            )
            return False

        try:
            self._rpc = Presence(APPLICATION_ID)
            self._rpc.connect()
            self._rpc.update(
                details=DETAILS,
                state=STATE,
                large_image=LARGE_IMAGE,
                large_text=LARGE_TEXT,
                start=self._started_at,
            )
            self._connected = True
            logger.info("Présence Discord H.A.P.P.Y. activée.")
            return True
        except Exception as exc:
            # L'absence de Discord ne doit jamais empêcher Happy de démarrer.
            logger.info("Discord indisponible, présence ignorée : %s", exc)
            self._rpc = None
            self._connected = False
            return False

    def set_activity(self, details: str, state: str) -> bool:
        """Met à jour les deux lignes affichées dans l'activité Discord."""
        if not self._connected or self._rpc is None:
            return False
        try:
            self._rpc.update(
                details=details,
                state=state,
                large_image=LARGE_IMAGE,
                large_text=LARGE_TEXT,
                start=self._started_at,
            )
            return True
        except Exception as exc:
            logger.warning("Impossible de mettre à jour Discord Rich Presence : %s", exc)
            self._connected = False
            self._rpc = None
            return False

    def start_async(self) -> None:
        """Démarre la présence en arrière-plan : HAPPY n'attend jamais Discord."""
        import threading
        threading.Thread(target=self.start, name="happy-discord", daemon=True).start()

    def stop(self) -> None:
        """Déconnecte RPC et retire l'activité H.A.P.P.Y. de Discord."""
        if self._rpc is not None:
            try:
                self._rpc.clear()
            except Exception:
                pass
            try:
                self._rpc.close()
            except Exception:
                pass
        self._rpc = None
        self._connected = False
        logger.info("Présence Discord H.A.P.P.Y. arrêtée.")
