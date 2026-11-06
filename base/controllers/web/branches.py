import json
from core.routing import Request, Response
from core.routing.decorator import require_permission
from core.page_builder import Page, Component
from base.components import admin_layout


class BranchesWebController:
    """
    Contrôleur Web pour la SPA Structure & Agences (/admin/branches).
    Sert la coquille HTML ultra-légère sans requêtes SQL directes (§8.6).
    """

    @staticmethod
    @require_permission("base.branches:read")
    async def admin_branches(request: Request, response: Response):
        """
        SPA Shell Route pour la gestion des succursales et agences (/admin/branches).
        Sert le squelette HTML ultra-léger instantanément sans requêtes SQL directes (§8.6).
        MelodiJS, MelodiRouter (hash mode) et MelodiStore prennent le relais côté client.
        """
        content = Component(module_name="base", name="branches_shell")
        content.add_template("spa/branches_shell.html")
        page = Page("Gestion des Agences", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def admin_switch_branch(request: Request, response: Response):
        """
        Bascule de l'agence active en session.
        """
        form = request.form
        branch_id = form.get("branch_id")

        user_raw = request.get_session("user_payload")
        user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw

        if user:
            user_branches = user.get("branches", [])
            is_authorized = user.get("is_sudo") or any(b.get("id") == branch_id for b in user_branches)

            if branch_id == "all" and user.get("is_sudo"):
                user["active_branch"] = "all"
                response.set_session("user_payload", json.dumps(user))
            elif is_authorized:
                user["active_branch"] = branch_id
                response.set_session("user_payload", json.dumps(user))

        referrer = request.headers.get("Referer", "/admin")
        return response.redirect(referrer)
