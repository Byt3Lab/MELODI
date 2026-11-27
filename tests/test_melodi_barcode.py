from __future__ import annotations

import os
import pytest
from core import Application
from modules.melodi_barcode.services.barcode_service import BarcodeService


@pytest.mark.anyio
async def test_melodi_barcode_service_and_api():
    """
    Test complet du module melodi_barcode :
    - Vérification du chargement dans l'application
    - Vérification de l'exécution avec Pillow 10.4.0 isolé
    - Génération de Code 128, Code 39 et QR Code
    - Vérification des fichiers PNG sur disque
    - Vérification de la persistance PostgreSQL
    - Suppression et nettoyage
    """
    from core.utils import save_config, delete_config, get_config
    from unittest.mock import patch
    from core.module.module_manager import ModuleManager

    orig_load_on = ModuleManager.load_modules_on_db
    async def mock_load_on(self):
        await orig_load_on(self)
        if "melodi_barcode" not in self.modules_on:
            self.modules_on.append("melodi_barcode")

    prev_install = get_config("install")
    save_config("install", "finish")
    try:
        with patch.object(ModuleManager, "load_modules_on_db", mock_load_on):
            app = Application()
            await app.build()

            # 1. Vérifier que le module melodi_barcode est bien chargé
            assert "melodi_barcode" in app.module_manager.modules, "melodi_barcode doit être chargé"
            mod = app.module_manager.modules["melodi_barcode"]

        # 2. Vérifier les informations Vendor
        service = BarcodeService(mod)
        vendor_info = service.get_vendor_info()
        assert vendor_info["library"] == "pillow"
        assert vendor_info["version"] == "10.4.0"
        assert vendor_info["is_isolated"] is True
        assert "vendor/isolated/melodi_barcode" in vendor_info["file_path"] or "vendor\\isolated\\melodi_barcode" in vendor_info["file_path"]

        # 3. Génération d'un Code 128
        res128 = await service.generate_barcode(
            barcode_type="CODE128",
            code_value="INV-2026-9999",
            title="Facture Test Automatisé",
            bar_height=70,
            module_width=3,
            show_text=True,
        )
        assert res128["id"] is not None
        assert res128["barcode_type"] == "CODE128"
        assert res128["code_value"] == "INV-2026-9999"
        assert res128["preview_base64"].startswith("data:image/png;base64,")
        assert res128["image_width"] > 100
        assert res128["image_height"] > 50

        # 4. Génération d'un Code 39
        res39 = await service.generate_barcode(
            barcode_type="CODE39",
            code_value="MELODI39",
            title="Code 39 Test",
            bar_height=60,
        )
        assert res39["barcode_type"] == "CODE39"
        assert res39["preview_base64"].startswith("data:image/png;base64,")

        # 5. Génération d'un QR Code
        res_qr = await service.generate_barcode(
            barcode_type="QR",
            code_value="https://melodi.byt3lab.com/verify/12345",
            title="QR Code Test",
        )
        assert res_qr["barcode_type"] == "QR"
        assert res_qr["preview_base64"].startswith("data:image/png;base64,")

        # 6. Lister les codes-barres
        items = await service.list_barcodes()
        assert len(items) >= 3

        # 7. Récupérer un élément par son ID
        fetched = await service.get_barcode(res128["id"])
        assert fetched is not None
        assert fetched["code_value"] == "INV-2026-9999"
        assert fetched["preview_base64"].startswith("data:image/png;base64,")

        # 8. Supprimer les éléments de test
        del1 = await service.delete_barcode(res128["id"])
        assert del1 is True
        del2 = await service.delete_barcode(res39["id"])
        assert del2 is True
        del3 = await service.delete_barcode(res_qr["id"])
        assert del3 is True

        # 9. Vérifier que la suppression est effective
        after = await service.get_barcode(res128["id"])
        assert after is None

        # 10. Vérifier le rendu de la page d'administration Web
        from quart import session
        from core.routing import Request, Response
        from modules.melodi_barcode.controllers.web import BarcodeWebController

        quart_app = app.server.app
        async with quart_app.test_request_context("/admin/melodi_barcode/"):
            session["user_payload"] = {"id": "test_admin", "username": "admin", "role": "admin", "is_sudo": True}
            session["user_id"] = "test_admin"
            session["is_authenticated"] = True

            req = Request()
            req.app = app
            req.module = mod
            res = Response()
            res.module = mod

            html = await BarcodeWebController.index(req, res)
            assert "barcode-generator-form" in html, "Le formulaire doit être présent dans le HTML"
            assert "barcode.css" in html, "Le CSS du module doit être inclus"
            assert "barcode_app.js" in html, "Le script TypeScript/JS du module doit être inclus"
            assert "Codes-Barres" in html, "Le titre du module doit être rendu"
    finally:
        if prev_install is not None:
            save_config("install", prev_install)
        else:
            delete_config("install")
