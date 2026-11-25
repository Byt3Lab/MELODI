from core.routing import Request, Response
from core.page_builder import Page
from ...components import layout_comp, header_comp, footer_comp, home_page_comp, home_welcome_comp, error_database_connexion_page_comp, finish_install_page_comp

class HomeWebController:
    @staticmethod
    async def home(request: Request, response: Response):
        component = layout_comp().add(home_page_comp())
        component.add(header_comp(), "header")
        page = Page("melodi erp", component)
        return await response.render_page(page)

    @staticmethod
    async def home_welcome(request: Request, response: Response):
        booted_mode = getattr(request.app, "booted_mode", "installer")
        is_finish_install = request.app.config.is_finish_install()
        is_installed = request.app.config.is_installed()

        # Si l'installation est finalisée mais le serveur n'a pas encore redémarré en mode normal ERP :
        if is_installed and booted_mode != "normal":
            from ...components import restart_required_page_comp
            from core.utils import get_restart_instructions
            lang = request.get_session("lang") or getattr(request.app.config, "LANG", "fr")
            context = get_restart_instructions(request.app, target_mode="normal", lang=lang)
            context["boot_id"] = getattr(request.app, "boot_id", "")
            component = layout_comp().add(restart_required_page_comp(context=context))
            page = Page("melodi erp - redémarrage requis", component)
            return await response.render_page(page)

        # Si l'enrôlement est fait mais le serveur n'a pas encore redémarré : bloquer et afficher la demande de redémarrage
        if is_finish_install and booted_mode != "finish_install":
            from ...components import restart_required_page_comp
            from core.utils import get_restart_instructions
            lang = request.get_session("lang") or getattr(request.app.config, "LANG", "fr")
            context = get_restart_instructions(request.app, target_mode="finish_install", lang=lang)
            context["boot_id"] = getattr(request.app, "boot_id", "")
            component = layout_comp().add(restart_required_page_comp(context=context))
            page = Page("melodi erp - redémarrage requis", component)
            return await response.render_page(page)

        if is_finish_install and booted_mode == "finish_install":
            return response.redirect("/install/finish")

        response.set_session("install_progress", 0)
        component = layout_comp().add(home_welcome_comp())
        page = Page("melodi erp installation", component)
        return await response.render_page(page)

    @staticmethod
    async def error_database_connexion(request: Request, response: Response):
        component = layout_comp().add(error_database_connexion_page_comp())
        page = Page("melodi erp", component)
        return await response.render_page(page)

    @staticmethod
    async def finish_install(request: Request, response: Response):
        booted_mode = getattr(request.app, "booted_mode", "finish_install")
        is_installed = request.app.config.is_installed()

        # Si l'installation est finalisée mais le serveur n'a pas encore redémarré en mode normal :
        if is_installed and booted_mode != "normal":
            from ...components import restart_required_page_comp
            from core.utils import get_restart_instructions
            lang = request.get_session("lang") or getattr(request.app.config, "LANG", "fr")
            context = get_restart_instructions(request.app, target_mode="normal", lang=lang)
            context["boot_id"] = getattr(request.app, "boot_id", "")
            component = layout_comp().add(restart_required_page_comp(context=context))
            page = Page("melodi erp - redémarrage requis", component)
            return await response.render_page(page)

        context = {
            "prefix_table": getattr(request.app.config, "PREFIX_TABLE", "ml_"),
            "db_host": getattr(request.app.config, "DB_HOST", "localhost"),
            "db_name": getattr(request.app.config, "DB_NAME", "melodi"),
            "config": request.app.config,
            "boot_id": getattr(request.app, "boot_id", "")
        }
        component = layout_comp().add(finish_install_page_comp(context=context))
        page = Page("melodi erp", component)
        return await response.render_page(page)