from __future__ import annotations

import os
import pytest
from core import Application
from core.module.vendor_manager import CentralVendorManager
from modules.melodi_pdf.services.pdf_service import PdfService


@pytest.mark.anyio
async def test_vendor_fpdf2_integration():
    """
    Test d'intégration démontrant que le gestionnaire CentralVendorManager
    charge bien la bibliothèque tierce fpdf2 depuis le magasin partagé /vendor/.
    """
    from core.utils import save_config, delete_config, get_config
    from unittest.mock import patch
    from core.module.module_manager import ModuleManager

    orig_load_on = ModuleManager.load_modules_on_db
    async def mock_load_on(self):
        await orig_load_on(self)
        if "melodi_pdf" not in self.modules_on:
            self.modules_on.append("melodi_pdf")

    prev_install = get_config("install")
    save_config("install", "finish")
    try:
        with patch.object(ModuleManager, "load_modules_on_db", mock_load_on):
            app = Application()
            await app.build()

            # 1. Vérifier que le module melodi_pdf est bien chargé
            assert "melodi_pdf" in app.module_manager.modules, "melodi_pdf doit être chargé"
            mod = app.module_manager.modules["melodi_pdf"]

        # 2. Vérifier l'état du magasin vendor
        cvm = CentralVendorManager.get_instance(app.config.PATH_DIR_RACINE)
        manifest = cvm.load_manifest()
        assert "packages" in manifest
        assert "fpdf2" in manifest["packages"], "fpdf2 doit être référencé dans le manifest vendor"
        assert "melodi_pdf" in manifest["packages"]["fpdf2"]["used_by"]

        # 3. Vérifier que le service charge bien fpdf2 depuis /vendor/
        service = PdfService(mod)
        vendor_info = service.get_vendor_info()
        assert vendor_info["library"] == "fpdf2"
        assert vendor_info["loaded_from_vendor"] is True, "fpdf2 doit être chargé depuis /vendor/"
        assert "/vendor/" in vendor_info["file_path"]
        assert vendor_info["isolation_mode"] == "shared"

        # 4. Générer un PDF via le service
        doc = await service.generate_pdf(
            title="Rapport d'Audit Test Automatisé",
            subtitle="Vérification de la pile Vendor",
            content="Contenu textuel généré automatiquement pour les tests unitaires.",
            author="Pytest Suite",
            orientation="P",
            badge_status="CERTIFIÉ",
        )

        assert doc["id"] is not None
        assert doc["file_path"] is not None
        assert os.path.isfile(doc["file_path"]), "Le fichier PDF doit exister sur le disque"
    finally:
        if prev_install is not None:
            save_config("install", prev_install)
        else:
            delete_config("install")
    assert doc["file_size"] > 0
    assert doc["page_count"] >= 1

    # 5. Vérifier que c'est un binaire PDF valide
    with open(doc["file_path"], "rb") as f:
        header = f.read(5)
        assert header == b"%PDF-", "L'en-tête du fichier doit être un en-tête PDF valide"

    # 6. Vérifier la lecture et la persistance en base de données
    fetched = await service.get_document(doc["id"])
    assert fetched is not None
    assert fetched["title"] == "Rapport d'Audit Test Automatisé"
    assert fetched["author"] == "Pytest Suite"

    # 7. Nettoyage
    deleted = await service.delete_document(doc["id"])
    assert deleted is True
    assert not os.path.exists(doc["file_path"]), "Le fichier doit avoir été supprimé du disque"
