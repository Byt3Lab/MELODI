"""
core/melodi_orm/exceptions.py
=============================
Exceptions personnalisées pour MelodiORM.
"""

from __future__ import annotations


class MelodiORMException(Exception):
    """Exception de base pour toutes les erreurs de MelodiORM."""
    pass


class RelationNotAvailableError(MelodiORMException):
    """
    Exception levée lorsqu'une relation pointe vers un modèle ou un module 
    qui n'est pas disponible, non installé ou non chargé.
    """

    def __init__(self, model_name: str, relation_name: str, target_model: str) -> None:
        self.model_name = model_name
        self.relation_name = relation_name
        self.target_model = target_model
        
        # Format "base.Contact" -> le module est "base"
        target_parts = target_model.split(".", 1)
        self.missing_module = target_parts[0] if len(target_parts) > 1 else "unknown"
        
        message = (
            f"La relation '{relation_name}' sur le modèle '{model_name}' "
            f"pointe vers le modèle absent '{target_model}'. "
            f"Le module '{self.missing_module}' est requis mais n'est pas chargé ou installé."
        )
        super().__init__(message)
