class BaseModuleTables:
    """
    Classe parente enrichie pour la centralisation et l'analyse 
    architecturale des tables SQL de l'ERP MELODI.
    """

    @classmethod
    def get_all(cls) -> dict[str, str]:
        """Retourne toutes les tables définies en MAJUSCULES (Nom technique -> Nom SQL)."""
        return {
            attr.lower(): getattr(cls, attr)
            for attr in dir(cls)
            if not attr.startswith("__") and attr.isupper()
        }

    @classmethod
    def has_table(cls, sql_table_name: str) -> bool:
        """Vérifie si une table SQL physique (ex: 'melodi_suku_students') appartient à ce module."""
        return sql_table_name.strip().lower() in cls.get_all().values()

    @classmethod
    def get_key_by_table_name(cls, sql_table_name: str) -> str | None:
        """
        Retrouve la clé d'origine à partir du nom SQL physique.
        Exemple : 'melodi_base_users' -> 'users'
        """
        target = sql_table_name.strip().lower()
        for key, value in cls.get_all().items():
            if value == target:
                return key
        return None

    @classmethod
    def get_system_tables(cls) -> list[str]:
        """
        Optionnel : Retourne uniquement les tables critiques ou de configuration.
        À surcharger dans le module enfant si nécessaire.
        """
        # Par défaut, on peut décider que les tables contenant 'settings' ou 'config' sont systèmes
        return [v for v in cls.get_all().values() if "settings" in v or "config" in v]