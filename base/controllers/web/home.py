from core.routing import Request, Response
from core.page_builder import Page
from ...components import layout_comp, header_comp, footer_comp, home_page_comp, home_welcome_comp, error_database_connexion_page_comp, finish_install_page_comp

class HomeWebController:
    @staticmethod
    async def home(request: Request, response: Response):
        component = layout_comp().add(home_page_comp())
        component.add(header_comp(), "header").add(footer_comp(), "footer")
        page = Page("melodi erp", component)
        return await response.render_page(page)

    @staticmethod
    async def home_welcome(request: Request, response: Response):
        if request.app.config.is_installing():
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
        component = layout_comp().add(finish_install_page_comp())
        page = Page("melodi erp", component)
        return await response.render_page(page)