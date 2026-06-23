import re
from core.routing import WebController
from core.routing.request import Request
from core.routing.response import Response
from core.utils import path_exist, read_file, read_binary_file, join_paths


class StaticBaseIconsController(WebController):
    async def handler(self, request: Request, response: Response):
        name = request.query.get("name")
        fill = request.query.get("fill", "")
        size = request.query.get("size", "")

        if not name:
            return await self.router.abort(400, "Missing name parameter")

        icon_path = join_paths(self.app.config.PATH_DIR_RACINE, "base", "static", "icons", f"{name}.svg")

        if not path_exist(icon_path):
            return await self.router.abort(404, "Icon not found")

        content = read_file(icon_path, "r", "utf-8")

        if size:
            content = re.sub(r'(<svg[^>]*?)\sheight="[^"]*"', r'\1', content)
            content = re.sub(r'(<svg[^>]*?)\swidth="[^"]*"', r'\1', content)
            content = re.sub(r'(<svg)', f'\\1 width="{size}" height="{size}"', content)

        if fill:
            if re.search(r'<svg[^>]*\sfill="[^"]*"', content):
                content = re.sub(r'(<svg[^>]*\s)fill="[^"]*"', f'\\1fill="{fill}"', content)
            else:
                content = re.sub(r'(<svg)', f'\\1 fill="{fill}"', content)

        res = await self.router.make_response(content, 200, {"Content-Type": "image/svg+xml"})
        res.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return res


class StaticModuleImgController(WebController):
    async def handler(self, request: Request, response: Response):
        name = request.query.get("name")
        target = request.query.get("target", "icon")

        if not name:
            return await self.router.abort(400, "Missing name parameter")

        if target not in ["icon", "banner"]:
            return await self.router.abort(400, "Invalid target parameter")

        img_path = join_paths(self.app.config.PATH_DIR_RACINE, "modules", name, "static", f"{target}.png")

        if not path_exist(img_path):
            return await self.router.abort(404, f"{target.capitalize()} not found")

        content = read_binary_file(img_path)
        res = await self.router.make_response(content, 200, {"Content-Type": "image/png"})
        res.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return res


class StaticOrgImgController(WebController):
    async def handler(self, request: Request, response: Response):
        name = request.query.get("name")

        if not name:
            return await self.router.abort(400, "Missing name parameter")

        img_path = join_paths(self.app.config.PATH_DIR_RACINE, "static", "orgs", f"{name}.png")

        if not path_exist(img_path):
            return await self.router.abort(404, "Image not found")

        content = read_binary_file(img_path)
        res = await self.router.make_response(content, 200, {"Content-Type": "image/png"})
        res.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return res
