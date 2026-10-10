import pytest
from core.utils.translation import t, _, interpolate, Translation


def test_interpolate_basic_and_missing():
    text = "Bonjour [username], votre solde est de [balance] [currency]."
    res = interpolate(text, {"username": "Alice", "balance": "100", "currency": "EUR"})
    assert res == "Bonjour Alice, votre solde est de 100 EUR."

    # Variable manquante : conservée intacte
    res_partial = interpolate(text, {"username": "Bob"})
    assert res_partial == "Bonjour Bob, votre solde est de [balance] [currency]."

    # Contexte vide ou invalide
    assert interpolate(text, None) == text
    assert interpolate(text, {}) == text
    assert interpolate("", {"a": "1"}) == ""


def test_translation_with_context_dict():
    # En français : disposition naturelle
    res_fr = t("demo.welcome_user", lang="fr", context={"username": "Gaetan", "count": 4})
    assert res_fr == "Bienvenue Gaetan, vous avez 4 tâches en attente."

    # En anglais : disposition différente
    res_en = t("demo.welcome_user", lang="en", context={"username": "Gaetan", "count": 4})
    assert res_en == "Welcome Gaetan, 4 tasks are waiting for you."

    # Inversion de structure grammaticale
    order_fr = t("demo.order_status", lang="fr", context={"order_id": "CMD-104", "customer": "Acme SAS"})
    assert order_fr == "La commande CMD-104 a été expédiée à Acme SAS."

    order_en = t("demo.order_status", lang="en", context={"order_id": "CMD-104", "customer": "Acme SAS"})
    assert order_en == "To Acme SAS, order CMD-104 was successfully dispatched."


def test_fallback_with_context_dict():
    # Clé inexistante avec valeur par défaut contenant des variables [variable]
    res = t("custom.unknown_key", default="Erreur survenue pour l'utilisateur [user] code [code]", context={"user": "Charlie", "code": 404})
    assert res == "Erreur survenue pour l'utilisateur Charlie code 404"

    # Alias _
    res_alias = _("custom.unknown_key", default="Hello [name]", context={"name": "World"})
    assert res_alias == "Hello World"


def test_module_t_with_context_dict():
    from base.module import Base
    class MockApp:
        class Config:
            LANG = "fr"
            PATH_DIR_BASE_MODULE = "base"
            PATH_DIR_MODULES = "modules"
        config = Config()
        class MockPrefixTable:
            def get(self, module_name):
                return "base_"
        prefix_table = MockPrefixTable()

    app = MockApp()
    mod = Base(name="base", router_name="base")
    mod.init(app, "base")

    val_fr = mod.t("demo.welcome_user", lang="fr", context={"username": "David", "count": 12})
    assert val_fr == "Bienvenue David, vous avez 12 tâches en attente."

    val_en = mod.t("demo.welcome_user", lang="en", context={"username": "David", "count": 12})
    assert val_en == "Welcome David, 12 tasks are waiting for you."
