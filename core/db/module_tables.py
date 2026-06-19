class ModuleTables:
    """
    Classe parente abstraite pour la centralisation des tables SQL.
    Toutes les classes de modules qui en héritent bénéficient automatiquement
    de la méthode get_all() dynamique.
    """

    @classmethod
    def get_all(cls) -> dict[str, str]:
        """
        Analyse la classe enfant et retourne automatiquement toutes les 
        constantes de tables définies en MAJUSCULES.
        """
        return {
            attr.lower(): getattr(cls, attr)
            for attr in dir(cls)
            if not attr.startswith("__") and attr.isupper()
        }