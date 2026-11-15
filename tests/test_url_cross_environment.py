"""
Tests validating parity between Python backend _url and JavaScript frontend _url.
"""

import json
import subprocess
import pytest
from core.utils.url import _url


@pytest.mark.parametrize(
    "scope,options",
    [
        ("static", {"module": "base", "path": ["re", "df.js"], "v": "1.0.0"}),
        ("static", {"module": "base", "path": "css/app.css", "v": "2.1.0"}),
        ("static", {"module": "melodi_product", "path": ["img", "photo.png"], "v": "3.0"}),
        ("icons", {"name": "search", "color": "red"}),
        ("icons", {"name": "dashboard", "fill": "#10b981", "size": 24}),
        ("icons", {"name": "settings", "raw": True, "v": "0.9"}),
        ("icons", {"name": "sub/folder/icon", "color": "#002a4e"}),
    ]
)
def test_cross_environment_parity(scope, options):
    """Ensure Python and compiled JavaScript produce byte-identical URLs."""
    py_result = _url(scope, options)

    js_code = f"""
    import('./base/static/utils/url.js').then(m => {{
        const res = m._url({json.dumps(scope)}, {json.dumps(options)});
        process.stdout.write(res);
    }}).catch(err => {{
        process.stderr.write(err.message);
        process.exit(1);
    }});
    """

    proc = subprocess.run(
        ["node", "-e", js_code],
        capture_output=True,
        text=True,
        check=True
    )

    js_result = proc.stdout.strip()
    assert py_result == js_result, f"Parity mismatch! Python: {py_result} != JS: {js_result}"
