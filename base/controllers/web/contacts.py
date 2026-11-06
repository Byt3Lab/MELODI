from core.routing import Request, Response
from core.routing.decorator import require_permission
from core.page_builder import Page, Component
from base.components import admin_layout


class ContactsWebController:
    """
    Contrôleur Web pour la SPA Gestion des Contacts (/admin/contacts).
    Sert la coquille HTML ultra-légère sans requêtes SQL directes (§8.6).
    """

    @staticmethod
    @require_permission("base.contacts:read")
    async def admin_contacts(request: Request, response: Response):
        """
        SPA Shell Route pour la gestion des contacts (/admin/contacts).
        Gère également les redirections transparentes pour les anciennes URLs MPA :
        - /admin/base/contacts/view?contact_id=... -> /admin/contacts#/view/...
        - /admin/base/contacts/edit?contact_id=... -> /admin/contacts#/edit/...
        - /admin/base/contacts/add -> /admin/contacts#/new
        MelodiJS, MelodiRouter (hash mode) et MelodiStore prennent le relais côté client.
        """
        path = getattr(request, "path", "") or ""
        query = getattr(request, "query", {}) or {}
        contact_id = query.get("contact_id") or query.get("id")

        if contact_id:
            if "edit" in path:
                return response.redirect(f"/admin/contacts#/edit/{contact_id}")
            elif "view" in path:
                return response.redirect(f"/admin/contacts#/view/{contact_id}")
        elif "add" in path or "new" in path:
            return response.redirect("/admin/contacts#/new")

        content = Component(module_name="base", name="contacts_shell")
        content.add_template("spa/contacts_shell.html")
        page = Page("Gestion des Contacts", admin_layout(content))
        return await response.render_page(page)
