from __future__ import annotations

import os
import shutil
from typing import Any


def is_supervision_managed(app: Any) -> bool:
    """Retourne True si l'instance est actuellement verrouillée en mode supervisé ('managed')."""
    return str(getattr(app, "supervision_mode", "standalone") or "standalone").strip().lower() == "managed"


def managed_mode_blocked_response(response: Any, action_label: str = "Cette opération"):
    """Retourne une réponse HTTP 403 standardisée lorsque l'instance est en mode supervisé."""
    return response.render_json(
        {
            "success": False,
            "status": "error",
            "code": "SUPERVISION_MANAGED",
            "error": (
                f"{action_label} est verrouillée car cette instance est gérée par le Superviseur Central "
                "(mode 'managed'). Effectuez cette action depuis le tableau de bord du Superviseur Central."
            ),
            "message": (
                f"{action_label} est verrouillée car cette instance est gérée par le Superviseur Central."
            ),
        },
        status_code=403,
    )


def ensure_supervisor_caller(app: Any, payload: dict[str, Any] | None = None) -> tuple[bool, str]:
    """Vérifie que l'appelant d'un hook privilégié base.supervisor_* est bien le module superviseur autorisé."""
    owner = getattr(app, "supervision_owner", None)
    caller = (payload or {}).get("_caller_module")
    if owner != "melodi_supervisor_instance":
        return False, "Accès refusé : aucun agent superviseur autorisé n'est actif sur cette instance."
    if caller and caller != owner:
        return False, f"Accès refusé : module appelant '{caller}' non autorisé."
    return True, "ok"


class LocalZipFileStorage:
    """Adaptateur léger compatible avec file_storage (.filename + async save(dest)) pour les hooks de base."""

    def __init__(self, source_path: str, filename: str | None = None):
        self.source_path = source_path
        self.filename = filename or os.path.basename(source_path)

    async def save(self, destination_path: str) -> None:
        shutil.copy2(self.source_path, destination_path)
