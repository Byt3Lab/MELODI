"""
Adversarial Stress Test Suite for MELODI Universal URL Helper (_url)

Tests edge cases, traversal vectors, malformed inputs, unicode normalization,
cache invalidation dynamics, race conditions, and boundary constraints.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote
import pytest

from core.utils.url import (
    _url,
    UrlRegistry,
    url_registry,
    register_scope,
    resolve_static_url,
    resolve_icons_url,
    resolve_asset_version,
    _get_file_content_hash,
    _get_module_version,
    PATH_DIR_BASE_MODULE,
    PATH_DIR_MODULES,
)


# ==============================================================================
# FIXTURES
# ==============================================================================

@pytest.fixture
def clean_registry():
    """Restores global registry state after test."""
    original_scopes = dict(url_registry._scopes)
    try:
        yield url_registry
    finally:
        url_registry._scopes = dict(original_scopes)


@pytest.fixture
def dynamic_static_file():
    """Creates a temporary static file under base/static/ for filesystem testing."""
    test_dir = os.path.join(PATH_DIR_BASE_MODULE, "static", "adversarial_tmp")
    os.makedirs(test_dir, exist_ok=True)
    file_path = os.path.join(test_dir, "test_asset.js")
    with open(file_path, "w", encoding="utf-8") as f:
        f.write("console.log('version 1');")

    try:
        yield "adversarial_tmp/test_asset.js", file_path
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)
        if os.path.exists(test_dir):
            shutil.rmtree(test_dir, ignore_errors=True)


# ==============================================================================
# 1. ADVERSARIAL PATH TRAVERSAL & NORMALIZATION
# ==============================================================================

class TestAdversarialPathTraversal:
    """Stress-test path normalization against directory traversal payloads."""

    @pytest.mark.parametrize("payload", [
        "..",
        "../",
        "..//",
        "..\\",
        "..\\..",
        "../../etc/passwd",
        "foo/../bar",
        "foo/../../bar",
        "foo/bar/../../..",
        "../foo",
        "dir/subdir/../../../../../../root.txt",
        "\\\\..\\\\..\\\\secret",
        "a/b/c/../../../../etc/shadow",
    ])
    def test_traversal_payloads_in_string_path_prohibited(self, payload: str):
        with pytest.raises(ValueError, match="Path traversal prohibited"):
            _url("static", {"module": "base", "path": payload})

    @pytest.mark.parametrize("payload_list", [
        [".."],
        ["..", "foo"],
        ["foo", ".."],
        ["foo", "..", "bar"],
        ["foo", "bar/../baz"],
        ["foo", "bar\\..\\baz"],
        ["sub", "..\\..\\etc", "passwd"],
        ["   ..   "],
    ])
    def test_traversal_payloads_in_list_path_prohibited(self, payload_list: list):
        with pytest.raises(ValueError, match="Path traversal prohibited"):
            _url("static", {"module": "base", "path": payload_list})

    def test_triple_and_quadruple_dots_treated_as_literal_filenames(self):
        """Dots that are not exact '..' (e.g. '...' or '....') should be treated as filenames."""
        res = _url("static", {"module": "base", "path": ".../test.js"})
        assert "/static/base/.../test.js?v=" in res

        res2 = _url("static", {"module": "base", "path": ["....", "test.js"]})
        assert "/static/base/..../test.js?v=" in res2

    def test_absolute_path_stripped_to_relative(self):
        """Leading slashes or absolute path formats must be stripped to prevent escaping static root."""
        res = _url("static", {"module": "base", "path": "/etc/passwd"})
        # Should not format as /static/base//etc/passwd or access root /etc/passwd
        assert res.startswith("/static/base/etc/passwd?v=")

        res2 = _url("static", {"module": "base", "path": "///deep///nested///file.js///"})
        assert res2.startswith("/static/base/deep/nested/file.js?v=")

    def test_single_dot_normalization(self):
        """Current directory dot ('.') segments must be stripped out cleanly."""
        res = _url("static", {"module": "base", "path": "./foo/./bar/./script.js"})
        assert res.startswith("/static/base/foo/bar/script.js?v=")

        res_list = _url("static", {"module": "base", "path": [".", "foo", ".", "bar.js", "."]})
        assert res_list.startswith("/static/base/foo/bar.js?v=")

    @pytest.mark.parametrize("empty_payload", [
        "",
        "   ",
        "\t\n",
        "/",
        "///",
        ".",
        "./.",
        "././.",
        ["."],
        [".", "."],
        [],
        [""],
        ["   ", "\t"],
        [None],
        [None, None],
        ["", None, "   "],
    ])
    def test_empty_or_degenerate_path_rejected(self, empty_payload):
        """All variations of empty, whitespace-only, or dot-only paths must raise ValueError."""
        with pytest.raises(ValueError, match="Path cannot be empty"):
            _url("static", {"module": "base", "path": empty_payload})

    def test_extremely_long_path_segments(self):
        """Stress-test with 1,000 segments to ensure no stack overflow or degradation."""
        segments = [f"seg_{i}" for i in range(500)]
        segments.append("final.js")
        res = _url("static", {"module": "base", "path": segments})
        assert res.startswith("/static/base/seg_0/seg_1/")
        assert "final.js?v=" in res


# ==============================================================================
# 2. ADVERSARIAL MODULE PARAMETER ATTACKS
# ==============================================================================

class TestAdversarialModuleAttacks:
    """Stress-test the 'module' option against traversal and malformed inputs."""

    @pytest.mark.parametrize("bad_module", [
        "..",
        "../",
        "../base",
        "base/..",
        "base/sub",
        "base\\sub",
        "/base",
        "base/",
        "c:\\windows",
        "base/../../etc",
    ])
    def test_malformed_or_traversal_module_raises_value_error(self, bad_module: str):
        with pytest.raises(ValueError, match="Invalid module name"):
            _url("static", {"module": bad_module, "path": "app.js"})

    @pytest.mark.parametrize("empty_module", [
        "",
        "   ",
        "\t\n",
    ])
    def test_empty_module_raises_value_error(self, empty_module: str):
        with pytest.raises(ValueError, match="Module name cannot be empty"):
            _url("static", {"module": empty_module, "path": "app.js"})

    @pytest.mark.parametrize("invalid_type", [
        None,
        123,
        12.34,
        True,
        False,
        ["base"],
        {"name": "base"},
        object(),
    ])
    def test_invalid_module_types(self, invalid_type):
        if invalid_type is None:
            with pytest.raises(ValueError, match="Missing required option 'module'"):
                _url("static", {"module": invalid_type, "path": "app.js"})
        else:
            with pytest.raises(TypeError, match="The 'module' option must be a string"):
                _url("static", {"module": invalid_type, "path": "app.js"})

    def test_nonexistent_module_graceful_fallback(self):
        """Nonexistent modules must not raise an unhandled exception, falling back to '1.0.0'."""
        res = _url("static", {"module": "ghost_module_xyz", "path": "vendor/lib.js"})
        assert res == "/static/ghost_module_xyz/vendor/lib.js?v=1.0.0"

    def test_corrupted_infos_json_fallback(self):
        """If a module's infos.json is malformed or unreadable, it should gracefully fall back to 1.0.0."""
        test_mod_dir = os.path.join(PATH_DIR_MODULES, "test_corrupt_mod")
        os.makedirs(test_mod_dir, exist_ok=True)
        infos_path = os.path.join(test_mod_dir, "infos.json")
        with open(infos_path, "w", encoding="utf-8") as f:
            f.write("{ invalid json content ...")

        try:
            # Force cache clearance for _get_module_version if needed
            _get_module_version.cache_clear()
            res = _url("static", {"module": "test_corrupt_mod", "path": "script.js"})
            assert res == "/static/test_corrupt_mod/script.js?v=1.0.0"
        finally:
            if os.path.exists(test_mod_dir):
                shutil.rmtree(test_mod_dir, ignore_errors=True)
            _get_module_version.cache_clear()


# ==============================================================================
# 3. UNICODE, SPECIAL CHARACTERS & URL ENCODING
# ==============================================================================

class TestAdversarialUnicodeAndEncoding:
    """Stress-test international characters, emojis, and URL-sensitive symbols."""

    @pytest.mark.parametrize("unicode_path, expected_part", [
        ("العربية/ملف.js", "%D8%A7%D9%84%D8%B9%D8%B1%D8%A8%D9%8A%D8%A9/%D9%85%D9%84%D9%81.js"),
        ("中文/脚本.js", "%E4%B8%AD%E6%96%87/%E8%84%9A%E6%9C%AC.js"),
        ("русский/файл.css", "%D1%80%D1%83%D1%81%D1%81%D0%BA%D0%B8%D0%B9/%D1%84%D0%B0%D0%B9%D0%BB.css"),
        ("🎉/🚀.png", "%F0%9F%8E%89/%F0%9F%9A%80.png"),
        ("café au lait/style.css", "caf%C3%A9%20au%20lait/style.css"),
    ])
    def test_unicode_paths_are_properly_percent_encoded(self, unicode_path, expected_part):
        res = _url("static", {"module": "base", "path": unicode_path})
        assert expected_part in res

    def test_url_reserved_characters_in_filenames(self):
        """Characters like spaces, ?, &, # in filenames must be escaped properly."""
        res = _url("static", {"module": "base", "path": "file with spaces & symbols#1?.js"})
        assert "file%20with%20spaces%20%26%20symbols%231%3F.js" in res

    def test_rfc3986_unreserved_characters_preserved(self):
        """Unreserved characters (-._~) should remain unescaped."""
        res = _url("static", {"module": "base", "path": "my-file_v1.0~beta.js"})
        assert "my-file_v1.0~beta.js" in res


# ==============================================================================
# 4. ICONS SCOPE ADVERSARIAL STRESS
# ==============================================================================

class TestAdversarialIconsScope:
    """Adversarial stress tests for icons scope formatting."""

    @pytest.mark.parametrize("svg_name", [
        "settings.svg",
        "settings.SVG",
        "settings.sVg",
        "settings.SvG",
    ])
    def test_svg_extension_case_insensitive_stripping(self, svg_name: str):
        res = _url("icons", {"name": svg_name})
        assert res == "/static_base_icons?name=settings"

    @pytest.mark.parametrize("invalid_name", [
        ".svg",
        ".SVG",
        "   .svg   ",
        "",
        "   ",
        "\t\n",
    ])
    def test_empty_or_extension_only_icon_name_raises(self, invalid_name: str):
        with pytest.raises(ValueError, match="Icon name cannot be empty"):
            _url("icons", {"name": invalid_name})

    @pytest.mark.parametrize("invalid_type", [
        None,
        123,
        True,
        ["icon"],
        {"icon": "settings"},
    ])
    def test_invalid_icon_name_types(self, invalid_type):
        if invalid_type is None:
            with pytest.raises(ValueError, match="Missing required option 'name'"):
                _url("icons", {"name": invalid_type})
        else:
            with pytest.raises(TypeError, match="The 'name' option must be a string"):
                _url("icons", {"name": invalid_type})

    def test_icon_name_with_special_characters_encoded(self):
        res = _url("icons", {"name": "star & heart#1"})
        assert "name=star%20%26%20heart%231" in res

    def test_icon_fill_hex_cases(self):
        # 3-char hex with #
        assert _url("icons", {"name": "c", "fill": "#fff"}) == "/static_base_icons?name=c&fill=%23fff"
        # 6-char hex with #
        assert _url("icons", {"name": "c", "fill": "#10b981"}) == "/static_base_icons?name=c&fill=%2310b981"
        # 8-char hex (with alpha)
        assert _url("icons", {"name": "c", "fill": "#10b981cc"}) == "/static_base_icons?name=c&fill=%2310b981cc"
        # Already %23 encoded should not be double encoded to %2523
        assert _url("icons", {"name": "c", "fill": "%2310b981"}) == "/static_base_icons?name=c&fill=%2310b981"
        # CSS rgb notation
        assert _url("icons", {"name": "c", "fill": "rgb(255, 0, 0)"}) == "/static_base_icons?name=c&fill=rgb%28255%2C%200%2C%200%29"

    def test_icon_xss_injection_in_color_and_size_encoded(self):
        """Attributes injection attempts must be percent-encoded by quote()."""
        res = _url("icons", {"name": "c", "fill": 'red" onmouseover="alert(1)'})
        assert '"' not in res
        assert "%22" in res

        res_size = _url("icons", {"name": "c", "size": '24" width="999'})
        assert '"' not in res_size
        assert "%22" in res_size

    @pytest.mark.parametrize("size_val, expected_param", [
        (24, "size=24"),
        ("24", "size=24"),
        ("24px", "size=24"),
        (" 36PX ", "size=36"),
        (0, "size=0"),
        ("0", "size=0"),
        ("0px", "size=0"),
        ("2.5rem", "size=2.5rem"),
    ])
    def test_icon_size_variations(self, size_val, expected_param):
        res = _url("icons", {"name": "icon", "size": size_val})
        assert expected_param in res

    def test_icon_raw_mode_variations(self):
        # Raw without version
        res1 = _url("icons", {"name": "home", "raw": True})
        assert res1 == "/static/base/icons/home.svg"

        # Raw with .svg passed
        res2 = _url("icons", {"name": "home.svg", "raw": True})
        assert res2 == "/static/base/icons/home.svg"

        # Raw with explicit version override
        res3 = _url("icons", {"name": "home", "raw": True, "v": "2.1.0"})
        assert res3 == "/static/base/icons/home.svg?v=2.1.0"

        # Raw with version alias
        res4 = _url("icons", {"name": "home", "raw": True, "version": "3.0.0"})
        assert res4 == "/static/base/icons/home.svg?v=3.0.0"


# ==============================================================================
# 5. CACHE INVALIDATION & DYNAMIC FILESYSTEM BEHAVIOR
# ==============================================================================

class TestAdversarialCacheInvalidation:
    """Empirical verification of cache invalidation upon file alteration and edge conditions."""

    def test_file_modification_invalidates_content_hash(self, dynamic_static_file):
        rel_path, abs_path = dynamic_static_file

        # 1. First resolution: should compute initial SHA256 hash
        url1 = _url("static", {"module": "base", "path": rel_path})
        token1 = url1.split("?v=")[1]
        assert len(token1) == 8

        # 2. Re-resolve immediately without modifying: should be identical (cache hit)
        url2 = _url("static", {"module": "base", "path": rel_path})
        assert url2 == url1

        # 3. Modify content and force a timestamp increment of at least 1 second
        time.sleep(1.05)
        with open(abs_path, "w", encoding="utf-8") as f:
            f.write("console.log('version 2 - modified content');")
        os.utime(abs_path, None)  # Refresh mtime

        # 4. Third resolution: mtime changed -> must produce a DIFFERENT hash
        url3 = _url("static", {"module": "base", "path": rel_path})
        token3 = url3.split("?v=")[1]
        assert token3 != token1, f"Hash was not invalidated after content modification! ({token1} == {token3})"

    def test_deleted_file_falls_back_to_module_version(self, dynamic_static_file):
        rel_path, abs_path = dynamic_static_file

        # Resolve while file exists
        url_before = _url("static", {"module": "base", "path": rel_path})
        assert len(url_before.split("?v=")[1]) == 8

        # Delete the file
        os.remove(abs_path)

        # Resolving now must fall back to base module infos.json version ("0.1.0")
        url_after = _url("static", {"module": "base", "path": rel_path})
        assert url_after.endswith("?v=0.1.0")

    def test_file_created_after_initial_miss(self):
        """If a file does not exist at first, then is created, it should transition to content hash."""
        test_dir = os.path.join(PATH_DIR_BASE_MODULE, "static", "adversarial_late")
        os.makedirs(test_dir, exist_ok=True)
        file_path = os.path.join(test_dir, "late.js")
        rel_path = "adversarial_late/late.js"

        try:
            # 1. Misses file -> gets module version
            url_miss = _url("static", {"module": "base", "path": rel_path})
            assert url_miss.endswith("?v=0.1.0")

            # 2. File is created
            with open(file_path, "w", encoding="utf-8") as f:
                f.write("now I exist!")

            # 3. Next call should detect file and compute SHA-256 hash
            url_hit = _url("static", {"module": "base", "path": rel_path})
            token = url_hit.split("?v=")[1]
            assert token != "0.1.0"
            assert len(token) == 8
        finally:
            if os.path.exists(file_path):
                os.remove(file_path)
            if os.path.exists(test_dir):
                shutil.rmtree(test_dir, ignore_errors=True)

    def test_empty_zero_byte_file(self):
        """0-byte file should compute valid SHA-256 of empty bytes ('e3b0c442')."""
        test_dir = os.path.join(PATH_DIR_BASE_MODULE, "static", "adversarial_empty")
        os.makedirs(test_dir, exist_ok=True)
        empty_file = os.path.join(test_dir, "empty.css")
        with open(empty_file, "wb") as f:
            pass

        try:
            res = _url("static", {"module": "base", "path": "adversarial_empty/empty.css"})
            # SHA-256 of empty string is e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
            assert res.endswith("?v=e3b0c442")
        finally:
            if os.path.exists(empty_file):
                os.remove(empty_file)
            if os.path.exists(test_dir):
                shutil.rmtree(test_dir, ignore_errors=True)

    def test_multithreaded_concurrency(self, dynamic_static_file):
        """Verify thread safety under heavy concurrent access."""
        rel_path, abs_path = dynamic_static_file
        results = []
        errors = []

        def worker():
            try:
                for _ in range(50):
                    res = _url("static", {"module": "base", "path": rel_path})
                    results.append(res)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=worker) for _ in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        assert len(results) == 1000
        # All 1000 results should be identical
        assert len(set(results)) == 1


# ==============================================================================
# 6. SCOPE REGISTRY EXTENSIBILITY & STRESS
# ==============================================================================

class TestAdversarialRegistryStress:
    """Stress tests on UrlRegistry registration, overwriting, and mass scopes."""

    def test_register_and_format_500_custom_scopes(self, clean_registry):
        reg = UrlRegistry(register_defaults=False)
        for i in range(500):
            scope_name = f"scope_{i}"
            reg.register_scope(scope_name, lambda opts, s=scope_name: f"/{s}/{opts.get('id', 0)}")

        assert len(reg.list_scopes()) == 500

        # Verify formatting across random scopes
        for i in (0, 42, 250, 499):
            res = reg.format_url(f"scope_{i}", {"id": i * 10})
            assert res == f"/scope_{i}/{i * 10}"

        # Clean unregister
        for i in range(500):
            assert reg.unregister_scope(f"scope_{i}") is True
        assert len(reg.list_scopes()) == 0

    def test_options_with_massive_unrelated_payload(self):
        """Excess options should not break static or icons handlers."""
        heavy_options = {f"junk_key_{i}": f"junk_value_{i}" for i in range(500)}
        heavy_options["module"] = "base"
        heavy_options["path"] = "heavy.js"

        res = _url("static", heavy_options)
        assert res.startswith("/static/base/heavy.js?v=")

    def test_options_mutation_does_not_corrupt_registry(self):
        opts = {"module": "base", "path": "mutate.js"}
        res1 = _url("static", opts)
        opts["module"] = "other"
        opts["path"] = "changed.js"
        res2 = _url("static", opts)
        assert res1 != res2
        assert "/static/base/mutate.js" in res1
        assert "/static/other/changed.js" in res2

    def test_handler_raising_exception_bubbles_up(self, clean_registry):
        def crashing_handler(options):
            raise RuntimeError("Database disconnected in scope handler")

        clean_registry.register_scope("crashing", crashing_handler)
        with pytest.raises(RuntimeError, match="Database disconnected"):
            _url("crashing", {})
