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
