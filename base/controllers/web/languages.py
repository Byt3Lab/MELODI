from core.routing import Request, Response


class LanguagesWebController:
    """
    Contrôleur Web pour la gestion des langues dans MELODI ERP.
    """

    @staticmethod
    async def switch_session_language(request: Request, response: Response):
        """Permet à l'utilisateur de changer sa langue de session active."""
        lang = (request.query.get("lang") or "fr").strip().lower()
        redirect_to = request.query.get("redirect") or request.referrer or "/admin/base"
        response.set_session("lang", lang)
        return response.redirect(redirect_to)


__all__ = ["LanguagesWebController"]
