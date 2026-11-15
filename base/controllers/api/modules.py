from core.routing.request import Request
from core.routing.response import Response
from base.services.module_service import ModuleService
from core.routing import Request, Response
from core.utils import is_docker
from core.utils.url import _url

MODULE_ICONS_MAP = {
    "melodi_hub": "/static_base_icons?name=hub&fill=4f46e5",
    "melodi_treasury": "/static_base_icons?name=account_balance&fill=059669",
    "melodi_mcp": "/static_base_icons?name=smart_toy&fill=0284c7",
    "melodi_economic": "/static_base_icons?name=trending_up&fill=10b981",
    "melodi_project": "/static_base_icons?name=view_kanban&fill=8b5cf6",
    "melodi_assets_management": "/static_base_icons?name=inventory_2&fill=f59e0b",
    "melodi_pos": "/static_base_icons?name=point_of_sale&fill=06b6d4",
    "melodi_accounting": "/static_base_icons?name=calculate&fill=3b82f6",
    "melodi_invoicing": "/static_base_icons?name=receipt_long&fill=10b981",
    "melodi_wallet": "/static_base_icons?name=account_balance_wallet&fill=6366f1",
    "melodi_product": "/static_base_icons?name=category&fill=0891b2",
    "melodi_website": "/static_base_icons?name=language&fill=ec4899",
    "melodi_automation": "/static_base_icons?name=auto_awesome&fill=f97316",
    "melodi_chat": "/static_base_icons?name=forum&fill=14b8a6",
    "melodi_communication": "/static_base_icons?name=campaign&fill=0284c7",
    "melodi_fastfood": "/static_base_icons?name=fastfood&fill=ea580c",
    "melodi_restaurant": "/static_base_icons?name=restaurant&fill=e11d48",
    "suku_school": "/static_base_icons?name=school&fill=7c3aed",
    "bobo_distribution": "/static_base_icons?name=shopping_cart&fill=059669",
    "byt3lab": "/static_base_icons?name=business&fill=475569",
    "example_supplier": "/static_base_icons?name=local_shipping&fill=0891b2",
    "base": "/static_base_icons?name=extension&fill=4f46e5",
}

class ModulesAPIController:
    @staticmethod
    async def admin_modules_api(request: Request, response: Response):
        raw_modules = request.app.module_manager.list_modules()
        result = []
        for m in raw_modules:
            infos = m.get("infos") or {}
            mod_name = m.get("name")
            is_active = bool(m.get("enabled", False) or m.get("is_active", False))
            display_name = infos.get("title") or infos.get("name") or m.get("display_name") or mod_name
            description = infos.get("description") or m.get("description", "")
            version = infos.get("version") or m.get("version", "1.0.0")
            author = infos.get("author") or m.get("author", "")
            is_system = mod_name == "base" or infos.get("type_distribution") == "core" or bool(m.get("is_system", False))
            
            raw_icon = infos.get("icon") or m.get("icon")
            if raw_icon:
                if str(raw_icon).startswith("http://") or str(raw_icon).startswith("https://") or str(raw_icon).startswith("/"):
                    icon_url = raw_icon
                elif str(raw_icon).startswith("name="):
                    icon_url = f"/static_base_icons?{raw_icon}"
                else:
                    icon_url = f"/static_base_icons?name={raw_icon}"
            elif mod_name in MODULE_ICONS_MAP:
                icon_url = MODULE_ICONS_MAP[mod_name]
            else:
                icon_url = f"/static_base_icons?name=extension&fill=4f46e5"

            readiness = request.app.module_manager.check_module_readiness(mod_name)

            result.append({
                "name": mod_name,
                "is_active": is_active,
                "enabled": is_active,
                "display_name": display_name,
                "description": description,
                "version": version,
                "author": author,
                "is_system": is_system,
                "icon": icon_url,
                "infos": infos,
                "path": m.get("path"),
                "readiness": readiness,
                "module_dependencies": readiness.get("module_dependencies", []),
                "python_dependencies": readiness.get("python_dependencies", []),
            })
        return response.render_json({
            "success": True,
            "data": result,
            "modules": result,
            "modules_len": len(result)
        })

    @staticmethod
    async def upload_module_to_install(request: Request, response: Response):
        return await ModulesAPIController._install(request, response, options={})

    @staticmethod
    async def _install(request: Request, response: Response, options: dict):
        files = request.files
        file_storage = files.get("file")
        form = request.form
        module_hash = form.get("module_hash") if form else None

        try:
            if module_hash and file_storage:
                setattr(file_storage, "_module_hash", module_hash)
        except Exception:
            pass

        resolved = {
            "allow_update": options.get("allow_update", False),
            "allow_upgrade": options.get("allow_upgrade", False),
            "allow_backup": options.get("allow_backup", False),
            "module_hash": module_hash,
        }

        module_service = ModuleService(module=request.module)
        success, message = await module_service.extract_and_install_zip(file_storage, resolved)

        if success:
            request.app.reload()
            return response.render_json({"message": message}, status_code=200)
        return response.render_json({"error": message}, status_code=400)

    @staticmethod
    async def upload_module_to_update(request: Request, response: Response):
        form = request.form
        allow_backup = form.get("allow_backup", "false").lower() == "true"
        allow_upgrade = form.get("allow_upgrade", "false").lower() == "true"
        module_name = form.get("module_name")
        module_hash = form.get("module_hash") if form else None

        if not request.app.module_manager.isInstall(module_name):
            return response.render_json({"error": f"Module {module_name} is not installed"}), 400

        # Reuse install logic with update options
        files = request.files
        file_storage = files.get("file")
        try:
            if module_hash and file_storage:
                setattr(file_storage, "_module_hash", module_hash)
        except Exception:
            pass

        module_service = ModuleService(module=request.module)
        success, message = await module_service.extract_and_install_zip(
            file_storage,
            {
                "module_name": module_name,
                "allow_update": True,
                "allow_upgrade": allow_upgrade,
                "allow_backup": allow_backup,
                "module_hash": module_hash
            },
        )
        if success:
            request.app.reload()
            return response.render_json({"message": message})
        return response.render_json({"error": message}), 400

    @staticmethod
    async def upload_core_to_update(request: Request, response: Response):
        if is_docker(request.app):
            error_msg = request.module.t(
                "base.docker_core_update_blocked",
                "La mise à jour du Core est désactivée dans un conteneur Docker. Veuillez passer par MELODI Launcher pour mettre à jour MELODI et relancer Docker."
            )
            return response.render_json({"error": error_msg}, status_code=403)

        files = request.files   
        file_storage = files.get("file")
        form = request.form
        allow_backup = form.get("allow_backup", "false").lower() == "true"
        allow_upgrade = form.get("allow_upgrade", "false").lower() == "true"
        module_hash = form.get("module_hash") if form else None

        try:
            if module_hash and file_storage:
                setattr(file_storage, "_module_hash", module_hash)
        except Exception:
            pass

        module_service = ModuleService(module=request.module)
        success, message = await module_service.extract_and_update_core_zip(
            file_storage,
            options={"allow_backup": allow_backup, "allow_upgrade": allow_upgrade, "module_hash": module_hash},
        )
        if success:
            request.app.reload()
            return response.render_json({"message": message})
        return response.render_json({"error": message}), 400

    @staticmethod
    async def on_module_api(request: Request, response: Response):
        mod = request.params.get("mod") or request.query.get("mod") or (request.json or {}).get("mod")
        success = await request.app.module_manager.on_module(mod)
        if success:
            request.app.reload()
            return response.render_json({"success": True, "module": mod})

        readiness = request.app.module_manager.check_module_readiness(mod)
        blockers = readiness.get("blockers", [])
        error_msg = "; ".join(blockers) if blockers else f"Impossible d'activer le module '{mod}'."
        return response.render_json({
            "success": False,
            "error": error_msg,
            "module": mod,
            "readiness": readiness
        }, status_code=400)

    @staticmethod
    async def activate_cascade_api(request: Request, response: Response):
        """Active un module et toutes ses dépendances requises inactives."""
        mod = request.params.get("mod") or request.query.get("mod") or (request.json or {}).get("mod")
        success, message, activated = await request.app.module_manager.on_module_with_dependencies(mod)
        if success:
            request.app.reload()
            return response.render_json({"success": True, "message": message, "activated": activated})

        readiness = request.app.module_manager.check_module_readiness(mod)
        return response.render_json({
            "success": False,
            "error": message,
            "readiness": readiness
        }, status_code=400)

    @staticmethod
    async def get_module_dependencies_api(request: Request, response: Response):
        """Retourne l'analyse détaillée des dépendances d'un module."""
        mod = request.params.get("mod") or request.query.get("mod")
        if not mod:
            return response.render_json({"success": False, "error": "Nom du module requis"}, status_code=400)
        readiness = request.app.module_manager.check_module_readiness(mod)
        return response.render_json({"success": True, "data": readiness})

    @staticmethod
    async def vendor_status_api(request: Request, response: Response):
        """Retourne le statut global du CentralVendorManager."""
        vm = getattr(request.app, "vendor_manager", None)
        if not vm:
            return response.render_json({"success": False, "error": "Vendor manager indisponible"}, status_code=500)
        return response.render_json({"success": True, "data": vm.get_status()})

    @staticmethod
    async def vendor_isolate_api(request: Request, response: Response):
        """Isole une bibliothèque Python pour un module spécifique."""
        body = request.json or {}
        module_name = body.get("module_name")
        package_spec = body.get("package_spec")
        if not module_name or not package_spec:
            return response.render_json({"success": False, "error": "module_name et package_spec requis"}, status_code=400)
        vm = getattr(request.app, "vendor_manager", None)
        if not vm:
            return response.render_json({"success": False, "error": "Vendor manager indisponible"}, status_code=500)
        success, message, ver = vm.isolate_package(module_name, package_spec)
        if success:
            request.app.reload()
            return response.render_json({"success": True, "message": message, "version": ver})
        return response.render_json({"success": False, "error": message}, status_code=400)

    @staticmethod
    async def vendor_unisolate_api(request: Request, response: Response):
        """Supprime l'isolation d'un paquet pour un module."""
        body = request.json or {}
        module_name = body.get("module_name")
        package_name = body.get("package_name")
        if not module_name or not package_name:
            return response.render_json({"success": False, "error": "module_name et package_name requis"}, status_code=400)
        vm = getattr(request.app, "vendor_manager", None)
        if not vm:
            return response.render_json({"success": False, "error": "Vendor manager indisponible"}, status_code=500)
        success, message = vm.unisolate_package(module_name, package_name)
        if success:
            request.app.reload()
            return response.render_json({"success": True, "message": message})
        return response.render_json({"success": False, "error": message}, status_code=400)

    @staticmethod
    async def vendor_clean_orphans_api(request: Request, response: Response):
        """Supprime les paquets orphelins non utilisés dans /vendor/."""
        vm = getattr(request.app, "vendor_manager", None)
        if not vm:
            return response.render_json({"success": False, "error": "Vendor manager indisponible"}, status_code=500)
        cleaned = vm.clean_orphans()
        return response.render_json({"success": True, "cleaned": cleaned, "count": len(cleaned)})

    @staticmethod
    async def vendor_uninstall_api(request: Request, response: Response):
        """Désinstalle un paquet Python spécifique du vendor s'il n'est utilisé par aucun module."""
        body = request.json or {}
        package_name = body.get("package_name") or request.query.get("pkg")
        force = bool(body.get("force", False))
        if not package_name:
            return response.render_json({"success": False, "error": "package_name requis"}, status_code=400)
        vm = getattr(request.app, "vendor_manager", None)
        if not vm:
            return response.render_json({"success": False, "error": "Vendor manager indisponible"}, status_code=500)
        success, message = vm.uninstall_package(package_name, force=force)
        if success:
            request.app.reload()
            return response.render_json({"success": True, "message": message})
        return response.render_json({"success": False, "error": message}, status_code=400)

    @staticmethod
    async def vendor_install_api(request: Request, response: Response):
        """Installe un paquet Python dans le vendor partagé ou en isolation."""
        body = request.json or {}
        package_spec = body.get("package_spec")
        mode = body.get("mode", "shared")
        module_name = body.get("module_name")
        if not package_spec:
            return response.render_json({"success": False, "error": "package_spec requis"}, status_code=400)
        vm = getattr(request.app, "vendor_manager", None)
        if not vm:
            return response.render_json({"success": False, "error": "Vendor manager indisponible"}, status_code=500)
        success, message, ver = vm.install_package_for_module(package_spec, mode=mode, module_name=module_name)
        if success:
            request.app.reload()
            return response.render_json({"success": True, "message": message, "version": ver})
        return response.render_json({"success": False, "error": message}, status_code=400)

    @staticmethod
    async def off_module_api(request: Request, response: Response):
        mod = request.params.get("mod") or request.query.get("mod") or (request.json or {}).get("mod")
        await request.app.module_manager.off_module(mod)
        request.app.reload()
        return response.render_json({"success": True, "module": mod})

    @staticmethod
    async def remove_module_api(request: Request, response: Response):
        mod = request.params.get("mod") or request.query.get("mod") or (request.json or {}).get("mod")
        module_service = ModuleService(module=request.module)
        success, message = await module_service.remove_module(mod)
        if success:
            request.app.reload()
            return response.render_json({"success": True, "message": message})
        return response.render_json({"success": False, "error": message}), 400

    @staticmethod
    async def bulk_action_api(request: Request, response: Response):
        """POST /api/base/modules/bulk-action"""
        body = request.json or {}
        action = body.get("action")
        module_names = body.get("modules") or []

        if not action or not module_names:
            return response.render_json({"success": False, "error": "Action et liste de modules requis"}, status_code=400)

        results = []
        for mod in module_names:
            try:
                if action == "enable":
                    await request.app.module_manager.on_module(mod)
                    results.append({"module": mod, "status": "enabled"})
                elif action == "disable":
                    await request.app.module_manager.off_module(mod)
                    results.append({"module": mod, "status": "disabled"})
                elif action == "remove":
                    svc = ModuleService(module=request.module)
                    ok, msg = await svc.remove_module(mod)
                    results.append({"module": mod, "status": "removed" if ok else "error", "message": msg})
            except Exception as e:
                results.append({"module": mod, "status": "error", "error": str(e)})

        request.app.reload()
        return response.render_json({"success": True, "results": results})

    @staticmethod
    async def get_hub_catalog_api(request: Request, response: Response):
        """GET /api/base/modules/hub-catalog"""
        category = request.query.get("category")
        search = (request.query.get("search") or "").lower().strip()

        # Catalog standard Melodi Hub
        catalog = [
            {
                "slug": "melodi_invoicing",
                "name": "Facturation & Devis",
                "category": "commerce",
                "category_label": "Commerce & Vente",
                "version": "2.1.0",
                "author": "MELODI Core Team",
                "price": "Gratuit",
                "rating": 4.9,
                "downloads": 12450,
                "description": "Émission des factures d'acompte, avoirs, devis et suivi des paiements.",
                "icon": _url("icons", {"name": "receipt_long", "fill": "#0b5ed7"}),
                "installed": request.app.module_manager.isInstall("melodi_invoicing"),
                "download_url": "https://hub.melodi-erp.com/packages/melodi_invoicing.zip"
            },
            {
                "slug": "melodi_crm",
                "name": "CRM & Pipeline Commercial",
                "category": "crm",
                "category_label": "Relation Client",
                "version": "1.8.4",
                "author": "MELODI Core Team",
                "price": "Gratuit",
                "rating": 4.8,
                "downloads": 8200,
                "description": "Gestion des opportunités d'affaires, prospection et entonnoir de vente.",
                "icon": _url("icons", {"name": "support_agent", "fill": "#10b981"}),
                "installed": request.app.module_manager.isInstall("melodi_crm"),
                "download_url": "https://hub.melodi-erp.com/packages/melodi_crm.zip"
            },
            {
                "slug": "melodi_stock",
                "name": "Stocks & Entrepôts",
                "category": "stock",
                "category_label": "Logistique",
                "version": "1.5.0",
                "author": "MELODI Core Team",
                "price": "Gratuit",
                "rating": 4.7,
                "downloads": 6120,
                "description": "Gestion multi-dépôts, mouvements d'entrées/sorties et alertes d'inventaire.",
                "icon": _url("icons", {"name": "inventory_2", "fill": "#f59e0b"}),
                "installed": request.app.module_manager.isInstall("melodi_stock"),
                "download_url": "https://hub.melodi-erp.com/packages/melodi_stock.zip"
            },
            {
                "slug": "melodi_pos",
                "name": "Point de Vente (POS / Caisse)",
                "category": "pos",
                "category_label": "Point de Vente",
                "version": "2.0.1",
                "author": "MELODI Core Team",
                "price": "Gratuit",
                "rating": 4.9,
                "downloads": 9540,
                "description": "Terminal de caisse tactile ultra-rapide pour vente au comptoir et tickets de caisse.",
                "icon": _url("icons", {"name": "point_of_sale", "fill": "#6366f1"}),
                "installed": request.app.module_manager.isInstall("melodi_pos"),
                "download_url": "https://hub.melodi-erp.com/packages/melodi_pos.zip"
            },
            {
                "slug": "melodi_restaurant",
                "name": "Restauration & Cuisine KDS",
                "category": "restaurant",
                "category_label": "Métiers Spécifiques",
                "version": "1.3.2",
                "author": "MELODI Core Team",
                "price": "Gratuit",
                "rating": 4.9,
                "downloads": 4310,
                "description": "Plan de salle interactif, commandes à table et écran cuisine KDS.",
                "icon": _url("icons", {"name": "restaurant", "fill": "#ec4899"}),
                "installed": request.app.module_manager.isInstall("melodi_restaurant"),
                "download_url": "https://hub.melodi-erp.com/packages/melodi_restaurant.zip"
            },
            {
                "slug": "melodi_accounting",
                "name": "Comptabilité Générale OHADA",
                "category": "accounting",
                "category_label": "Comptabilité & Finance",
                "version": "1.9.0",
                "author": "Byt3Lab Finance",
                "price": "Gratuit",
                "rating": 4.8,
                "downloads": 5740,
                "description": "Grand livre, balance générale, journaux comptables et bilan OHADA conforme.",
                "icon": _url("icons", {"name": "account_balance", "fill": "#14b8a6"}),
                "installed": request.app.module_manager.isInstall("melodi_accounting"),
                "download_url": "https://hub.melodi-erp.com/packages/melodi_accounting.zip"
            },
            {
                "slug": "melodi_hr",
                "name": "Ressources Humaines & Paie",
                "category": "hr",
                "category_label": "Ressources Humaines",
                "version": "1.2.0",
                "author": "MELODI Community",
                "price": "Gratuit",
                "rating": 4.6,
                "downloads": 3890,
                "description": "Gestion des contrats, congés, fiches de paie et organigramme.",
                "icon": _url("icons", {"name": "badge", "fill": "#8b5cf6"}),
                "installed": request.app.module_manager.isInstall("melodi_hr"),
                "download_url": "https://hub.melodi-erp.com/packages/melodi_hr.zip"
            }
        ]

        filtered = []
        for m in catalog:
            if category and category != 'all' and m["category"] != category:
                continue
            if search and search not in m["name"].lower() and search not in m["description"].lower():
                continue
            filtered.append(m)

        return response.render_json({"success": True, "data": filtered})

    @staticmethod
    async def get_updates_api(request: Request, response: Response):
        """GET /api/base/modules/updates"""
        core_info = {
            "current_version": "2.0.0",
            "latest_version": "2.0.0",
            "is_up_to_date": True,
            "release_notes": "Version stable de MELODI avec architecture Module-as-SPA complète."
        }
        module_updates = []
        return response.render_json({
            "success": True,
            "core": core_info,
            "modules": module_updates
        })

__all__ = ["ModulesAPIController"]
