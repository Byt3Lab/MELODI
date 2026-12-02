import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestDesignSystemModernization(unittest.TestCase):
    def test_01_no_raw_innerhtml_in_interactive_ds_scripts(self):
        """Vérifie l'absence d'innerHTML non sécurisé dans toast.ts, tooltip.ts et popover.ts."""
        for rel in (
            "base/static/design_system/components/toast/toast.ts",
            "base/static/design_system/components/tooltip/tooltip.ts",
            "base/static/design_system/components/popover/popover.ts",
        ):
            src = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn(".innerHTML", src, f"Raw innerHTML found in {rel}")
            self.assertIn(".textContent", src, f"Expected textContent usage in {rel}")

    def test_02_accessibility_keyboard_and_aria_in_ds_scripts(self):
        """Vérifie la présence des contrôles clavier et ARIA dans modal, drawer, dropdown, tabs, carousel, collapse."""
        modal_src = (ROOT / "base/static/design_system/components/modal/modal.ts").read_text(encoding="utf-8")
        self.assertIn("Escape", modal_src)
        self.assertIn("previouslyFocusedEl", modal_src)
        self.assertIn("aria-modal", modal_src)

        drawer_src = (ROOT / "base/static/design_system/components/drawer/drawer.ts").read_text(encoding="utf-8")
        self.assertIn("Escape", drawer_src)
        self.assertIn("previouslyFocusedEl", drawer_src)
        self.assertIn("aria-modal", drawer_src)

        dropdown_src = (ROOT / "base/static/design_system/components/dropdown/dropdown.ts").read_text(encoding="utf-8")
        self.assertIn("ArrowDown", dropdown_src)
        self.assertIn("Escape", dropdown_src)
        self.assertIn("aria-haspopup", dropdown_src)

        tabs_src = (ROOT / "base/static/design_system/components/tabs/tabs.ts").read_text(encoding="utf-8")
        self.assertIn("ArrowRight", tabs_src)
        self.assertIn("tabindex", tabs_src)

        carousel_src = (ROOT / "base/static/design_system/components/carousel/carousel.ts").read_text(encoding="utf-8")
        self.assertIn("touchstart", carousel_src)
        self.assertIn("prefers-reduced-motion", carousel_src)
        self.assertIn("aria-current", carousel_src)

        collapse_src = (ROOT / "base/static/design_system/components/collapse/collapse.ts").read_text(encoding="utf-8")
        self.assertIn("aria-expanded", collapse_src)

    def test_03_mobile_first_dark_mode_and_modern_css(self):
        """Vérifie color-scheme, prefers-reduced-motion, focus-visible, 44px touch targets et scrollbars standards."""
        tokens = (ROOT / "base/static/design_system/tokens.scss").read_text(encoding="utf-8")
        self.assertIn("color-scheme: light", tokens)
        self.assertIn("color-scheme: dark", tokens)
        self.assertIn("--ds-touch-target-min: 44px", tokens)

        dark = (ROOT / "base/static/design_system/themes/dark.scss").read_text(encoding="utf-8")
        self.assertIn("color-scheme: dark", dark)

        comps = (ROOT / "base/static/design_system/components.scss").read_text(encoding="utf-8")
        self.assertIn(":focus-visible", comps)
        self.assertIn("prefers-reduced-motion: reduce", comps)
        self.assertIn("pointer: coarse", comps)
        self.assertIn("100dvh", comps)
        self.assertIn("container-type: inline-size", comps)

        filters = (ROOT / "base/static/components/melodi-filters.scss").read_text(encoding="utf-8")
        self.assertIn("scrollbar-width: thin", filters)
        self.assertIn("scrollbar-color:", filters)
        self.assertIn("@supports not (scrollbar-color: auto)", filters)

    def test_04_templates_sri_autofill_switch_and_aria(self):
        """Vérifie SRI sur profile.html, switch natif, autocomplete et ARIA sur carousel/pagination."""
        profile = (ROOT / "base/templates/profile.html").read_text(encoding="utf-8")
        self.assertIn('integrity="sha384-', profile)
        self.assertIn('crossorigin="anonymous"', profile)
        self.assertIn('referrerpolicy="no-referrer"', profile)

        hub_settings = (ROOT / "base/templates/hub_settings.html").read_text(encoding="utf-8")
        self.assertIn("switch", hub_settings)

        reset_pwd = (ROOT / "base/templates/reset_password.html").read_text(encoding="utf-8")
        self.assertIn('autocomplete="new-password"', reset_pwd)

        carousel_tpl = (ROOT / "base/templates/design_system/components/carousel.html").read_text(encoding="utf-8")
        self.assertIn('aria-roledescription="carousel"', carousel_tpl)

        pagination_tpl = (ROOT / "base/templates/design_system/components/pagination.html").read_text(encoding="utf-8")
        self.assertIn("t('base.suivant_chevron'", pagination_tpl)

    def test_05_design_system_documentation_complete(self):
        """Vérifie la présence des sections Mobile-First, Sécurité, Accessibilité et API JS dans docs/design_system.md."""
        doc = (ROOT / "docs/design_system.md").read_text(encoding="utf-8")
        self.assertIn("Mobile-First", doc)
        self.assertIn("Sécurité Frontend", doc)
        self.assertIn("WCAG 2.1 AA", doc)
        self.assertIn("MelodiUI.*", doc)


if __name__ == "__main__":
    unittest.main()
