"""
Adversarial Stress Test Suite for Milestone 1: Universal URL Helper (_url)

Tests designed by Empirical Challenger 2 to aggressively probe:
1. Query string construction, injection vulnerabilities, and special character sanitization.
2. Icon color encoding permutations (hex, rgb, hsl, var, urlencoded, injection).
3. Directory traversal in icon names and static module names.
4. Custom scope overriding, scope lifecycle, concurrency, and handler contracts.
5. High-throughput repeated calls benchmark, cache behavior, and memory stability.
"""

from __future__ import annotations

import os
import threading
import time
import tracemalloc
import urllib.parse
import pytest

from core.utils.url import (
    _url,
    UrlRegistry,
    url_registry,
    register_scope,
    resolve_static_url,
    resolve_icons_url,
    _get_file_content_hash,
    _get_module_version,
)


@pytest.fixture
def isolated_reg() -> UrlRegistry:
    """Fixture providing a fresh isolated UrlRegistry instance."""
    return UrlRegistry(register_defaults=True)


# ==============================================================================
# 1. QUERY STRING CONSTRUCTION & INJECTION ATTACKS
# ==============================================================================

class TestAdversarialQueryStringInjection:
    """Adversarial tests probing query string construction and parameter injection."""

    def test_icon_color_with_query_parameter_injection(self):
        """
        Tests whether an ampersand in a hex color leaks into query parameters.
        Expected: The query parameter 'fill' must be safely encoded so '&' does not inject a new param.
        """
        res = _url("icons", {"name": "check", "color": "#10b981&admin=true"})
        # Parse the resulting URL query string
        parsed = urllib.parse.urlparse(res)
        query_params = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        # If 'admin' exists as a separate query parameter, injection succeeded!
        assert "admin" not in query_params, (
            f"VULNERABILITY: Query parameter injection succeeded! URL was: {res}"
        )

    def test_icon_color_with_unencoded_space(self):
        """
        Tests whether a space in a hex color is left unencoded.
        Expected: URLs must not contain literal whitespace characters.
        """
        res = _url("icons", {"name": "check", "color": "#10b981 abc"})
        assert " " not in res, f"DEFECT: Unencoded space in URL: {res}"

    def test_icon_color_with_html_attribute_breakout(self):
        """
        Tests whether double quotes in hex color are left unencoded.
        Expected: Double quotes must be percent-encoded as %22.
        """
        res = _url("icons", {"name": "check", "color": '#10b981" onload="alert(1)'})
        assert '"' not in res, f"DEFECT: Unencoded double quote in URL: {res}"

    def test_static_version_with_query_parameter_injection(self):
        """
        Tests whether version override safely encodes query delimiters.
        Expected: A version string like '1.0.0&role=admin' should not inject 'role=admin'.
        """
        res = _url("static", {"module": "base", "path": "app.js", "v": "1.0.0&role=admin"})
        parsed = urllib.parse.urlparse(res)
        query_params = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        assert "role" not in query_params, (
            f"VULNERABILITY: Query parameter injection in static version! URL was: {res}"
        )

    def test_static_version_with_unencoded_space(self):
        """
        Tests whether version override with spaces is encoded or literal.
        """
        res = _url("static", {"module": "base", "path": "app.js", "v": "1.0.0 beta"})
        assert " " not in res, f"DEFECT: Unencoded space in static URL: {res}"


# ==============================================================================
# 2. ICON COLOR ENCODING PERMUTATIONS
# ==============================================================================

class TestAdversarialIconColorPermutations:
    """Stress-testing all color encoding permutations and edge cases."""

    @pytest.mark.parametrize("hex_color, expected_prefix", [
        ("#10b981", "/static_base_icons?name=test&fill=%2310b981"),
        ("#FFF", "/static_base_icons?name=test&fill=%23FFF"),
        ("#fff", "/static_base_icons?name=test&fill=%23fff"),
        ("#10b981aa", "/static_base_icons?name=test&fill=%2310b981aa"),
        ("%2310b981", "/static_base_icons?name=test&fill=%2310b981"),
        ("%23fff", "/static_base_icons?name=test&fill=%23fff"),
    ])
    def test_valid_hex_permutations(self, hex_color, expected_prefix):
        """Tests standard hex, 3-digit, 8-digit, and pre-encoded hex colors."""
        res = _url("icons", {"name": "test", "color": hex_color})
        assert res == expected_prefix

    @pytest.mark.parametrize("named_color, expected_fill", [
        ("red", "red"),
        ("blue", "blue"),
        ("currentColor", "currentColor"),
        ("transparent", "transparent"),
        ("none", "none"),
    ])
    def test_named_colors(self, named_color, expected_fill):
        """Tests standard CSS named color values."""
        res = _url("icons", {"name": "test", "color": named_color})
        assert res == f"/static_base_icons?name=test&fill={expected_fill}"

    @pytest.mark.parametrize("css_func, expected_encoded", [
        ("rgb(255, 0, 0)", "rgb%28255%2C%200%2C%200%29"),
        ("rgba(0, 0, 0, 0.5)", "rgba%280%2C%200%2C%200%2C%200.5%29"),
        ("hsl(120, 100%, 50%)", "hsl%28120%2C%20100%25%2C%2050%25%29"),
        ("var(--ds-primary)", "var%28--ds-primary%29"),
    ])
    def test_css_function_colors(self, css_func, expected_encoded):
        """Tests functional CSS colors like rgb, rgba, hsl, and CSS custom properties."""
        res = _url("icons", {"name": "test", "color": css_func})
        assert res == f"/static_base_icons?name=test&fill={expected_encoded}"

    def test_whitespace_padded_color(self):
        """Tests color with leading/trailing whitespace."""
        res = _url("icons", {"name": "test", "color": "   #10b981   "})
        assert res == "/static_base_icons?name=test&fill=%2310b981"

    def test_empty_and_none_colors_omit_fill_parameter(self):
        """Tests that empty strings and None values omit the fill parameter cleanly."""
        assert _url("icons", {"name": "test", "color": ""}) == "/static_base_icons?name=test"
        assert _url("icons", {"name": "test", "fill": ""}) == "/static_base_icons?name=test"
        assert _url("icons", {"name": "test", "color": "   "}) == "/static_base_icons?name=test"
        assert _url("icons", {"name": "test", "color": None}) == "/static_base_icons?name=test"

    def test_fill_takes_precedence_over_color(self):
        """Tests that 'fill' overrides 'color' regardless of dictionary order."""
        res = _url("icons", {"name": "test", "color": "red", "fill": "blue"})
        assert res == "/static_base_icons?name=test&fill=blue"
        res2 = _url("icons", {"name": "test", "fill": "blue", "color": "red"})
        assert res2 == "/static_base_icons?name=test&fill=blue"


# ==============================================================================
# 3. DIRECTORY TRAVERSAL & MALICIOUS INPUT IN ICONS & MODULE
# ==============================================================================

class TestAdversarialDirectoryTraversal:
    """Probing directory traversal defenses in icons and static scopes."""

    def test_icon_raw_mode_directory_traversal(self):
        """
        Tests whether raw icon mode blocks directory traversal '../'.
        Expected: A traversal attempt like '../../secret' should be blocked or rejected.
        """
        res = _url("icons", {"name": "../../secret", "raw": True})
        # If the output directly contains '..', directory traversal is not neutralized
        assert ".." not in res, (
            f"VULNERABILITY: Raw icon mode allows directory traversal! Output: {res}"
        )

    def test_icon_name_slashes(self):
        """
        Tests whether icon name with path separators is safely handled.
        """
        res = _url("icons", {"name": "sub/folder/icon"})
        assert "sub" in res

    def test_static_module_with_spaces_or_query_delimiters(self):
        """
        Tests whether module name with spaces or query delimiters is rejected or quoted.
        """
        with pytest.raises(ValueError):
            # A module with '?' or space should be rejected or quoted
            res = _url("static", {"module": "base?evil=1", "path": "file.js"})
            assert "?" not in res.split("?")[0]


# ==============================================================================
# 4. CUSTOM SCOPE OVERRIDING & LIFECYCLE
# ==============================================================================

class TestAdversarialScopeLifecycle:
    """Stress-testing custom scope registration, overrides, and error resilience."""

    def test_register_duplicate_scope_without_overwrite_raises(self, isolated_reg: UrlRegistry):
        """Duplicate registration must be rejected."""
        isolated_reg.register_scope("custom", lambda opts: "/custom/1")
        with pytest.raises(ValueError, match="already registered"):
            isolated_reg.register_scope("custom", lambda opts: "/custom/2")

    def test_register_duplicate_scope_with_overwrite(self, isolated_reg: UrlRegistry):
        """Duplicate registration with overwrite=True succeeds."""
        isolated_reg.register_scope("custom", lambda opts: "/custom/1")
        isolated_reg.register_scope("custom", lambda opts: "/custom/2", overwrite=True)
        assert isolated_reg.format_url("custom", {}) == "/custom/2"

    def test_register_duplicate_scope_with_override_kwarg(self, isolated_reg: UrlRegistry):
        """Duplicate registration with override=True succeeds."""
        isolated_reg.register_scope("custom", lambda opts: "/custom/1")
        isolated_reg.register_scope("custom", lambda opts: "/custom/2", override=True)
        assert isolated_reg.format_url("custom", {}) == "/custom/2"

    def test_override_default_static_and_icons_scopes(self, isolated_reg: UrlRegistry):
        """Tests that default scopes can be safely customized or wrapped."""
        isolated_reg.register_scope("static", lambda opts: "/cdn/static", overwrite=True)
        assert isolated_reg.format_url("static", {}) == "/cdn/static"

    def test_unregister_and_re_register_scope(self, isolated_reg: UrlRegistry):
        """Tests scope unregistration lifecycle."""
        isolated_reg.register_scope("ephemeral", lambda opts: "/temp")
        assert isolated_reg.has_scope("ephemeral") is True
        assert isolated_reg.unregister_scope("ephemeral") is True
        assert isolated_reg.has_scope("ephemeral") is False
        assert isolated_reg.unregister_scope("ephemeral") is False

        with pytest.raises(ValueError, match="Unknown scope"):
            isolated_reg.format_url("ephemeral", {})

        isolated_reg.register_scope("ephemeral", lambda opts: "/re-registered")
        assert isolated_reg.format_url("ephemeral", {}) == "/re-registered"

    def test_scope_name_whitespace_handling(self, isolated_reg: UrlRegistry):
        """Tests whitespace stripping in scope registration and lookup."""
        isolated_reg.register_scope("  spaced_scope  ", lambda opts: "/spaced")
        assert isolated_reg.has_scope("spaced_scope") is True
        assert isolated_reg.format_url("  spaced_scope  ", {}) == "/spaced"
        assert isolated_reg.format_url("spaced_scope", {}) == "/spaced"

    def test_empty_or_whitespace_scope_raises(self, isolated_reg: UrlRegistry):
        """Empty or blank scope names must be rejected."""
        with pytest.raises(ValueError, match="Scope cannot be empty"):
            isolated_reg.register_scope("", lambda opts: "/bad")
        with pytest.raises(ValueError, match="Scope cannot be empty"):
            isolated_reg.register_scope("   ", lambda opts: "/bad")

    def test_handler_raising_exception_bubbles_cleanly(self, isolated_reg: UrlRegistry):
        """Tests that custom scope handler exceptions bubble up without corrupting registry."""
        def faulty_handler(opts):
            raise KeyError("missing_required_key")

        isolated_reg.register_scope("faulty", faulty_handler)
        with pytest.raises(KeyError, match="missing_required_key"):
            isolated_reg.format_url("faulty", {})
        # Registry still functions normally after failure
        assert isolated_reg.has_scope("static") is True

    def test_concurrent_multithreaded_scope_operations(self):
        """Tests concurrent registration, formatting, and listing under multi-threading."""
        reg = UrlRegistry(register_defaults=True)
        errors = []

        def worker(tid):
            try:
                for i in range(500):
                    scope_name = f"worker_{tid}_{i % 5}"
                    reg.register_scope(scope_name, lambda opts: f"/{scope_name}", overwrite=True)
                    reg.has_scope(scope_name)
                    reg.format_url(scope_name, {})
                    reg.list_scopes()
                    reg.unregister_scope(scope_name)
            except Exception as e:
                errors.append((tid, type(e), str(e)))

        threads = [threading.Thread(target=worker, args=(t,)) for t in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"Thread errors encountered: {errors}"


# ==============================================================================
# 5. HIGH-THROUGHPUT BENCHMARKING & MEMORY STABILITY
# ==============================================================================

class TestAdversarialBenchmarkingAndMemory:
    """Performance benchmarks and memory leak tests under rapid repeated requests."""

    def test_rapid_static_asset_benchmark(self):
        """Benchmarks 10,000 rapid calls for existing static file."""
        N = 10000
        start = time.perf_counter()
        for _ in range(N):
            _url("static", {"module": "base", "path": "css/base.css"})
        elapsed = time.perf_counter() - start
        avg_micros = (elapsed / N) * 1e6
        # Must execute within 0.5s total (< 50 microseconds per call)
        assert elapsed < 0.5, f"Benchmark too slow: {elapsed:.3f}s ({avg_micros:.2f} µs/call)"

    def test_rapid_icon_url_benchmark(self):
        """Benchmarks 10,000 rapid calls for icon URL formatting."""
        N = 10000
        start = time.perf_counter()
        for i in range(N):
            _url("icons", {"name": "search", "color": "#10b981", "size": 24})
        elapsed = time.perf_counter() - start
        avg_micros = (elapsed / N) * 1e6
        # Must execute within 0.3s total (< 30 microseconds per call)
        assert elapsed < 0.3, f"Icon benchmark too slow: {elapsed:.3f}s ({avg_micros:.2f} µs/call)"

    def test_memory_leak_under_high_volume_requests(self):
        """Verifies zero memory leak across 20,000 requests using tracemalloc."""
        tracemalloc.start()
        snap_start = tracemalloc.take_snapshot()

        for i in range(20000):
            _url("static", {"module": "base", "path": f"css/base.css"})
            _url("icons", {"name": "home", "color": "#10b981", "size": i % 32})

        snap_end = tracemalloc.take_snapshot()
        tracemalloc.stop()

        top_stats = snap_end.compare_to(snap_start, "lineno")
        total_growth = sum(stat.size_diff for stat in top_stats if stat.size_diff > 0)
        # Memory growth must be negligible (< 100 KB across 40,000 operations)
        assert total_growth < 100 * 1024, f"Memory growth too high: {total_growth} bytes"

    def test_lru_cache_capacity_overflow_and_eviction(self):
        """Verifies LRU cache behavior when saturated with 5,000 entries beyond maxsize."""
        initial_info = _get_file_content_hash.cache_info()
        for i in range(5000):
            _get_file_content_hash(f"/synthetic/file_{i}.txt", float(i))
        final_info = _get_file_content_hash.cache_info()
        assert final_info.currsize == 2048, (
            f"LRU cache exceeded maxsize 2048: currsize={final_info.currsize}"
        )
