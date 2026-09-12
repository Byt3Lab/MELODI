from .module import Module

class ApplicationModule(Module):
    def __init__(self, name:str, router_name:str):
        super().__init__(type_module="APPLICATION", name=name, router_name=router_name)

    def render_widget_template(self, template_name:str, **context):
        from os.path import join, exists
        import jinja2

        """Render un template de widget."""
        PATH_DIR_RACINE = self.app.config.PATH_DIR_RACINE

        if self.dirname == "base":
            PATH_DIR_TEMPLATE = join(PATH_DIR_RACINE, 'base', 'widgets', template_name+".html")
        else:
            PATH_DIR_TEMPLATE = join(PATH_DIR_RACINE, self.dirname, 'widgets', template_name+".html")

        if exists(PATH_DIR_TEMPLATE):
            with open(PATH_DIR_TEMPLATE, "r", encoding="utf-8") as f:
                template_str = f.read()

            def _render(**kwargs):
                ctx = {**context, **kwargs}
                if "stats" not in ctx or ctx["stats"] is None:
                    ctx["stats"] = {}
                return jinja2.Template(template_str).render(**ctx)

            return _render
        else:
            return None
  