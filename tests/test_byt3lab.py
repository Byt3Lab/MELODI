import pytest
from core import get_prefix_table
from modules.byt3lab_app.models.models import (
    Byt3labTables,
    Byt3labDivisionModel,
    Byt3labSolutionModel,
    Byt3labMessageModel,
    Byt3labSettingModel,
)
from modules.byt3lab_app.config import DEFAULT_SETTINGS, MATURITY_STATUSES
from modules.byt3lab_app.services.contact_service import ContactService
from modules.byt3lab_app.services.settings_service import SettingsService
from modules.byt3lab_app.module import module as byt3lab_module


def test_byt3lab_metadata():
    """Vérifie le nom et le routeur du module."""
    assert byt3lab_module.name == "byt3lab_app"
    assert byt3lab_module.router_name == "byt3lab_app"
    permissions = byt3lab_module._get_permissions()
    perm_names = [p.id.split(".", 1)[-1] for p in permissions]
    assert "byt3lab_app:read" in perm_names
    assert "byt3lab_app:admin" in perm_names


def test_byt3lab_table_names():
    """Vérifie le préfixage dynamique des tables SQL."""
    prefix = get_prefix_table("byt3lab")
    assert Byt3labTables.DIVISIONS == f"{prefix}divisions"
    assert Byt3labTables.SOLUTIONS == f"{prefix}solutions"
    assert Byt3labTables.MESSAGES == f"{prefix}messages"
    assert Byt3labTables.SETTINGS == f"{prefix}settings"
    assert Byt3labDivisionModel.__tablename__ == Byt3labTables.DIVISIONS
    assert Byt3labSolutionModel.__tablename__ == Byt3labTables.SOLUTIONS


def test_byt3lab_default_settings():
    """Vérifie la présence des coordonnées et textes par défaut."""
    assert "contact.email" in DEFAULT_SETTINGS
    assert "home.hero.title" in DEFAULT_SETTINGS
    assert "home.hero.signature" in DEFAULT_SETTINGS
    assert DEFAULT_SETTINGS["contact.phone"]["fr"] == "+237 696 87 94 75"
    assert "active" in MATURITY_STATUSES
    assert "in_development" in MATURITY_STATUSES
    assert "strategic" in MATURITY_STATUSES


@pytest.mark.anyio
async def test_contact_service_honeypot():
    """Vérifie que le honeypot bloque immédiatement les soumissions automatisées."""
    class DummySession:
        pass

    session = DummySession()
    # Cas 1 : Honeypot rempli (Bot)
    ok, msg, _ = await ContactService.process_submission(
        session=session,
        data={"name": "Bot", "email": "bot@spam.com", "message": "spam", "byt3lab_hp": "spambot"},
        client_ip="127.0.0.1",
        lang="fr"
    )
    assert ok is False
    assert "automatisée" in msg

    # Cas 2 : Champs obligatoires manquants
    ok2, msg2, _ = await ContactService.process_submission(
        session=session,
        data={"name": "", "email": "valid@email.com", "message": ""},
        client_ip="127.0.0.1",
        lang="fr"
    )
    assert ok2 is False
    assert "renseigner" in msg2


def test_byt3lab_rbac_roles_and_permissions():
    """Vérifie les 6 permissions granulaires et les 3 rôles par défaut (Lecteur, Éditeur, Admin)."""
    permissions = byt3lab_module._get_permissions()
    perm_names = {p.id.split(".", 1)[-1] for p in permissions}
    expected_perms = {
        "byt3lab_app:read",
        "byt3lab_app:write",
        "byt3lab_app:publish",
        "byt3lab_app:delete",
        "byt3lab_app:settings",
        "byt3lab_app:admin",
    }
    assert expected_perms.issubset(perm_names)

    roles = byt3lab_module._get_roles()
    roles_by_slug = {r.slug: r for r in roles}
    assert set(roles_by_slug.keys()) == {"byt3lab_reader", "byt3lab_editor", "byt3lab_admin"}

    # Lecteur : uniquement read
    reader_perms = [p.split(".", 1)[-1] for p in roles_by_slug["byt3lab_reader"].permissions]
    assert reader_perms == ["byt3lab_app:read"]

    # Éditeur : read, write, publish
    editor_perms = {p.split(".", 1)[-1] for p in roles_by_slug["byt3lab_editor"].permissions}
    assert editor_perms == {"byt3lab_app:read", "byt3lab_app:write", "byt3lab_app:publish"}

    # Admin : toutes les permissions
    admin_perms = {p.split(".", 1)[-1] for p in roles_by_slug["byt3lab_admin"].permissions}
    assert expected_perms.issubset(admin_perms)


def test_sanitize_model_data():
    """Vérifie le filtrage strict des colonnes dans les repositories."""
    from modules.byt3lab_app.repositories.utils import sanitize_model_data
    from modules.byt3lab_app.models.models import Byt3labProjectModel

    dirty = {
        "id": 99,
        "slug": "projet-test",
        "title_fr": "Projet Test",
        "title_en": "Test Project",
        "stack": "Python / MelodiJS",
        "impact_fr": "Gain 50%",
        "url": "https://example.com",
        "unknown_field": "malicious_or_computed",
        "created_at": "2026-01-01",
    }
    clean = sanitize_model_data(Byt3labProjectModel, dirty)
    assert "slug" in clean
    assert "stack" in clean
    assert "impact_fr" in clean
    assert "url" in clean
    assert "id" not in clean
    assert "unknown_field" not in clean
    assert "created_at" not in clean


def test_byt3lab_v1_metadata_and_no_rd_route():
    """Vérifie la version 1.0.0 et la suppression complète de la page R&D."""
    import json
    import os
    from modules.byt3lab_app.controllers.public_web import PublicWebController

    infos_path = os.path.join("modules", "byt3lab_app", "infos.json")
    with open(infos_path, "r", encoding="utf-8") as f:
        infos = json.load(f)
    assert infos["version"] == "1.0.0"
    assert infos["name"] == "byt3lab_app"

    assert not hasattr(PublicWebController, "recherche_innovation")
    assert not os.path.exists(os.path.join("modules", "byt3lab_app", "templates", "public", "recherche_innovation.html"))


def test_blog_service_and_seo_routes():
    """Vérifie BlogService (temps de lecture, JSON-LD) et les routes /lg-fr et /lg-en."""
    import json
    from modules.byt3lab_app.services.blog_service import BlogService
    from modules.byt3lab_app.services.seo_service import SeoService
    from modules.byt3lab_app.models.models import Byt3labTables

    assert Byt3labTables.BLOG_CATEGORIES == "ml_byt3lab_blog_categories"

    words_450 = "<p>" + " ".join(["melodi"] * 450) + "</p>"
    assert BlogService.compute_reading_time(words_450) == 3

    json_ld_str = BlogService.build_blog_posting_jsonld(
        {
            "title": "MELODI ERP Core",
            "summary": "Architecture modulaire",
            "author_name": "Byt3Lab",
            "category": "Ingénierie",
            "tags_list": ["MELODI", "ERP"],
        },
        canonical_url="https://byt3lab.com/lg-fr/blog/melodi-erp/",
        base_url="https://byt3lab.com",
    )
    parsed = json.loads(json_ld_str)
    assert parsed["@type"] == "BlogPosting"
    assert parsed["headline"] == "MELODI ERP Core"
    assert parsed["mainEntityOfPage"]["@id"] == "https://byt3lab.com/lg-fr/blog/melodi-erp/"

    robots = SeoService.generate_robots_txt("https://byt3lab.com")
    assert "Sitemap: https://byt3lab.com/sitemap.xml" in robots
    assert "Disallow: /admin/" in robots


def test_byt3lab_four_poles_redesign():
    """Vérifie la refonte autour des 4 pôles (sans rétrocompatibilité /technologies/)."""
    from modules.byt3lab_app.controllers.public_web import PublicWebController
    from modules.byt3lab_app.services.seo_service import SeoService

    for method in ("poles", "pole_software", "pole_web_services", "pole_equipment", "ngrafix", "solutions"):
        assert hasattr(PublicWebController, method), f"Missing {method}"
    assert not hasattr(PublicWebController, "technologies")
    assert not hasattr(PublicWebController, "division_detail")
    assert not hasattr(PublicWebController, "produits")

    paths = [p[0] for p in SeoService.STATIC_PATHS]
    for required in ("/poles/", "/poles/software/", "/poles/web-services/", "/poles/equipment/", "/poles/ngrafix/", "/solutions/"):
        assert required in paths, f"Missing {required} in sitemap STATIC_PATHS"
    assert "/technologies/" not in paths
