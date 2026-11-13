"""
Tests for _url helper integration in Jinja2 templates and PageBuilder.
"""

import asyncio
import pytest
from core.page_builder import Page, Component
from core.routing.response import Response
from core.utils.url import _url


def test_url_in_page_compile():
    """Verify _url is directly accessible inside Page.compile()."""
    page = Page(title="Test", root_component=Component(module_name="base", name="root"))
    
    tpl = '{{ _url("static", {"module": "base", "path": ["css", "app.css"], "v": "1.0.0"}) }}'
    res = page.compile(tpl)
    assert res == "/static/base/css/app.css?v=1.0.0"

    tpl_icon = '{{ _url("icons", {"name": "search", "color": "red"}) }}'
    res_icon = page.compile(tpl_icon)
    assert res_icon == "/static_base_icons?name=search&fill=red"


def test_url_in_response_render_page():
    """Verify _url is injected in Response.global_template_context and available during page render."""
    async def _run():
        response = Response()
        tpl = '<div data-url="{{ _url(\'static\', {\'module\': \'base\', \'path\': \'test.js\', \'v\': \'42\'}) }}"></div>'
        comp = Component(module_name="base", name="test_comp", template_str=tpl)
        
        page = Page(title="Test Page", root_component=comp)
        rendered = await response.render_page(page)
        assert '/static/base/test.js?v=42' in rendered

    asyncio.run(_run())
