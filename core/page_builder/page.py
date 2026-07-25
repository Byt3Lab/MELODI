from .component import Component
import jinja2

class Page:
    def __init__(self, title: str, root_component: Component, context: dict = {}):
        self.title = title
        self.root_component = root_component
        self.context = context
    
    def set_context(self, context: dict) -> None:
        self.context = context
    
    def update_context(self, context: dict) -> None:
        self.context.update(context)


    async def render(self):
        template, context = await self.root_component.render()
        self.context.update(context)
        self.context["title"] = self.title
        return self.compile(template, **self.context)

    def compile(self, _template_str_:str, **context):
        template = jinja2.Template(_template_str_)
        return template.render(**context)