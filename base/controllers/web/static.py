import re
from core.utils import path_exist, read_file, read_binary_file, join_paths
from core.routing import Request, Response

class StaticWebController:
    @staticmethod
    async def static_base_icons(request: Request, response: Response):
        name = request.query.get("name")
        fill = request.query.get("fill", "")
        size = request.query.get("size", "")

        if not name:
            return await response.abort(400, "Missing name parameter")

        icon_path = join_paths(request.app.config.PATH_DIR_RACINE, "base", "static", "icons", f"{name}.svg")

        if not path_exist(icon_path):
            return await response.abort(404, "Icon not found")

        content = read_file(icon_path, "r", "utf-8")

        if size:
            content = re.sub(r'(<svg[^>]*?)\sheight="[^"]*"', r'\1', content)
            content = re.sub(r'(<svg[^>]*?)\swidth="[^"]*"', r'\1', content)
            content = re.sub(r'(<svg)', f'\\1 width="{size}" height="{size}"', content)

        if fill:
            if fill.startswith("%23"):
                fill = "#" + fill[3:]
            elif re.match(r'^[0-9a-fA-F]{3,8}$', fill):
                fill = f"#{fill}"

            if re.search(r'<svg[^>]*\sfill="[^"]*"', content):
                content = re.sub(r'(<svg[^>]*\s)fill="[^"]*"', f'\\1fill="{fill}"', content)
            else:
                content = re.sub(r'(<svg)', f'\\1 fill="{fill}"', content)

        res = await response.make_response(content, 200, {"Content-Type": "image/svg+xml"})
        res.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return res

    @staticmethod
    async def static_module_img(request: Request, response: Response):
        name = request.query.get("name")
        target = request.query.get("target", "icon")

        if not name:
            return await response.abort(400, "Missing name parameter")

        if target not in ["icon", "banner"]:
            return await response.abort(400, "Invalid target parameter")

        img_path = join_paths(request.app.config.PATH_DIR_RACINE, "modules", name, "static", f"{target}.png")

        if not path_exist(img_path):
            # Si l'icône ou la bannière n'existe pas, renvoyer une image par défaut
            # ou lever une réponse vide/404 propre sans lever d'exception de trace
            if target == "icon":
                # Utiliser l'icône par défaut de base
                default_icon = join_paths(request.app.config.PATH_DIR_RACINE, "base", "static", "icon.png")
                if path_exist(default_icon):
                    content = read_binary_file(default_icon)
                    return await response.make_response(content, 200, {"Content-Type": "image/png"})
            
            # Sinon, renvoyer un statut 404 propre sans générer de traceback 500 dans le dispatcher
            res = await response.make_response(b"", 404, {"Content-Type": "image/png"})
            return res

        content = read_binary_file(img_path)
        res = await response.make_response(content, 200, {"Content-Type": "image/png"})
        res.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return res

    @staticmethod
    async def static_org_img(request: Request, response: Response):
        name = request.query.get("name")

        if not name:
            return await response.abort(400, "Missing name parameter")

        img_path = join_paths(request.app.config.PATH_DIR_RACINE, "static", "orgs", f"{name}.png")

        if not path_exist(img_path):
            return await response.abort(404, "Image not found")

        content = read_binary_file(img_path)
        res = await response.make_response(content, 200, {"Content-Type": "image/png"})
        res.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return res
