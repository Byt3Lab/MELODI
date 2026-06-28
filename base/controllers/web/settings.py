from core.routing.request import Request
from core.routing.response import Response
from core.routing import Request, Response


class SettingsWebController:
    @staticmethod
    async def admin_settings(request: Request, response: Response):
        return await response.render_template("admin_settings")

    @staticmethod
    async def settings_widgets(request: Request, response: Response):
        return await response.render_template("admin_widgets")

    @staticmethod
    async def settings_web_sites(request: Request, response: Response):
        site_active = request.app.website_manager.site_active
        sites = request.app.website_manager.get_sites()
        return await response.render_template(
            "admin_web_sites",
        sites=sites,
        sites_len=len(sites),
        site_active=site_active,
    )

    @staticmethod
    async def settings_web_site_on(request: Request, response: Response):
        web_site = request.query.get("web_site")
        try:
            request.app.website_manager.set_site_active(web_site)
        except Exception as e:
            print(f"Error activating site {web_site}: {e}")
        return response.redirect("/admin/base/settings/web_sites")

    @staticmethod
    async def settings_web_sites_clear(request: Request, response: Response):
        request.app.website_manager.clear()
        return response.redirect("/admin/base/settings/web_sites")
