from core.routing.request import Request
from core.routing.response import Response
from core.routing.decorator import require_permission
from base.services.module_service import ModuleService
from core.routing import Request, Response
from core.module.module_manager import ModuleManager
from core.utils import is_core_update_blocked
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
    "byt3lab_suku": "/static_base_icons?name=school&fill=7c3aed",
    "byt3lab_soko": "/static_base_icons?name=storefront&fill=059669",
    "byt3lab_app": "/static_base_icons?name=business&fill=475569",
    "bobo_distribution": "/static_base_icons?name=shopping_cart&fill=059669",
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
            ns = ModuleManager.parse_module_namespace(mod_name)
            publisher = ns["publisher"]
            if mod_name == "base" and not publisher:
                publisher = "melodi"

            result.append({
                "name": mod_name,
                "publisher": publisher,
                "short_name": ns["short_name"],
                "is_namespaced": ns["is_namespaced"],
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
            "modules_len": len(result),
            "supervision_mode": getattr(request.app, "supervision_mode", "standalone"),
        })

    @staticmethod
    async def upload_module_to_install(request: Request, response: Response):
        from base.services.supervision_guard import is_supervision_managed, managed_mode_blocked_response
        if is_supervision_managed(request.app):
            return managed_mode_blocked_response(response, "L'installation de module")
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

        form_allow_update = str(form.get("allow_update", "false")).lower() == "true" if form else False
        form_allow_upgrade = str(form.get("allow_upgrade", "false")).lower() == "true" if form else False
        form_allow_backup = str(form.get("allow_backup", "false")).lower() == "true" if form else False

        resolved = {
            "allow_update": options.get("allow_update", False) or form_allow_update,
            "allow_upgrade": options.get("allow_upgrade", False) or form_allow_upgrade,
            "allow_backup": options.get("allow_backup", False) or form_allow_backup,
            "module_hash": module_hash,
        }

        module_service = ModuleService(module=request.module)
        success, message = await module_service.extract_and_install_zip(file_storage, resolved)

        if success:
            request.app.reload()
            return response.render_json({"success": True, "message": message}, status_code=200)
        return response.render_json({"success": False, "error": message}, status_code=400)

    @staticmethod
    async def upload_module_to_update(request: Request, response: Response):
        form = request.form or {}
        allow_backup = str(form.get("allow_backup", "false")).lower() == "true"
        allow_upgrade = str(form.get("allow_upgrade", "false")).lower() == "true"
        module_name = (form.get("module_name") or "").strip() or None
        module_hash = (form.get("module_hash") or "").strip() or None

        files = request.files or {}
        file_storage = files.get("file")
        if not file_storage:
            return response.render_json(
                {"success": False, "error": "Aucune archive ZIP fournie."},
                status_code=400,
            )

        if module_name and not request.app.module_manager.isInstall(module_name):
            return response.render_json(
                {"success": False, "error": f"Le module '{module_name}' n'est pas installé."},
                status_code=400,
            )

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
                "require_existing": True,
                "allow_upgrade": allow_upgrade,
                "allow_backup": allow_backup,
                "module_hash": module_hash,
            },
        )
        if success:
            request.app.reload()
            return response.render_json({"success": True, "message": message}, status_code=200)
        return response.render_json({"success": False, "error": message}, status_code=400)

    @staticmethod
    async def upload_core_to_update(request: Request, response: Response):
        from base.services.supervision_guard import is_supervision_managed, managed_mode_blocked_response
        if is_supervision_managed(request.app):
            return managed_mode_blocked_response(response, "La mise à jour du Core")

        if is_core_update_blocked(request.app):
            error_msg = request.module.t(
                "base.docker_core_update_blocked",
                "La mise à jour du Core est désactivée dans un conteneur Docker. Veuillez passer par MELODI Launcher pour mettre à jour MELODI et relancer Docker."
            )
            return response.render_json({"success": False, "error": error_msg}, status_code=403)

        files = request.files or {}
        file_storage = files.get("file")
        if not file_storage:
            return response.render_json({"success": False, "error": "Aucune archive ZIP fournie."}, status_code=400)

        form = request.form or {}
        allow_backup = str(form.get("allow_backup", "false")).lower() == "true"
        allow_upgrade = str(form.get("allow_upgrade", "false")).lower() == "true"
        module_hash = (form.get("module_hash") or "").strip() or None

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
            return response.render_json({"success": True, "message": message}, status_code=200)
        return response.render_json({"success": False, "error": message}, status_code=400)

    @staticmethod
    async def on_module_api(request: Request, response: Response):
        from base.services.supervision_guard import is_supervision_managed, managed_mode_blocked_response
        if is_supervision_managed(request.app):
            return managed_mode_blocked_response(response, "L'activation d'un module")

        mod = request.params.get("mod") or request.query.get("mod") or (request.json or {}).get("mod")
        if not mod:
            return response.render_json({"success": False, "error": "Nom du module ('mod') requis."}, status_code=400)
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
        from base.services.supervision_guard import is_supervision_managed, managed_mode_blocked_response
        if is_supervision_managed(request.app):
            return managed_mode_blocked_response(response, "L'activation en cascade")

        mod = request.params.get("mod") or request.query.get("mod") or (request.json or {}).get("mod")
        if not mod:
            return response.render_json({"success": False, "error": "Nom du module ('mod') requis."}, status_code=400)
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
    async def get_virtual_fks_api(request: Request, response: Response):
        """GET /api/base/modules/virtual-fks — Graphe des clés étrangères virtuelles en RAM."""
        registry = getattr(request.app, "virtual_fks", None)
        if not registry:
            return response.render_json({
                "success": True,
                "nodes": [],
                "edges": [],
                "stats": {
                    "total_relations": 0,
                    "total_modules": 0,
                    "restrict_count": 0,
                    "set_null_count": 0,
                    "cascade_count": 0,
                },
            })

        module_filter = None
        if hasattr(request, "query") and request.query:
            module_filter = request.query.get("module")

        graph = registry.get_graph(module_filter=module_filter)
        return response.render_json({
            "success": True,
            **graph,
        })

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
        from base.services.supervision_guard import is_supervision_managed, managed_mode_blocked_response
        if is_supervision_managed(request.app):
            return managed_mode_blocked_response(response, "La désactivation d'un module")

        mod = request.params.get("mod") or request.query.get("mod") or (request.json or {}).get("mod")
        if not mod:
            return response.render_json({"success": False, "error": "Nom du module ('mod') requis."}, status_code=400)
        await request.app.module_manager.off_module(mod)
        request.app.reload()
        return response.render_json({"success": True, "module": mod})

    @staticmethod
    async def remove_module_api(request: Request, response: Response):
        from base.services.supervision_guard import is_supervision_managed, managed_mode_blocked_response
        if is_supervision_managed(request.app):
            return managed_mode_blocked_response(response, "La suppression d'un module")

        mod = request.params.get("mod") or request.query.get("mod") or (request.json or {}).get("mod")
        if not mod:
            return response.render_json({"success": False, "error": "Nom du module ('mod') requis."}, status_code=400)
        module_service = ModuleService(module=request.module)
        success, message = await module_service.remove_module(mod)
        if success:
            request.app.reload()
            return response.render_json({"success": True, "message": message}, status_code=200)
        return response.render_json({"success": False, "error": message}, status_code=400)

    @staticmethod
    async def bulk_action_api(request: Request, response: Response):
        """POST /api/base/modules/bulk-action"""
        from base.services.supervision_guard import is_supervision_managed, managed_mode_blocked_response
        if is_supervision_managed(request.app):
            return managed_mode_blocked_response(response, "Les actions en masse sur les modules")

        body = request.json or {}
        action = body.get("action")
        module_names = body.get("modules") or []

        if not action or not module_names:
            return response.render_json({"success": False, "error": "Action et liste de modules requis"}, status_code=400)

        results = []
        any_changed = False
        for mod in module_names:
            try:
                if action == "enable":
                    ok = await request.app.module_manager.on_module(mod)
                    if ok:
                        any_changed = True
                        results.append({"module": mod, "status": "enabled"})
                    else:
                        readiness = request.app.module_manager.check_module_readiness(mod)
                        blockers = readiness.get("blockers", [])
                        err_msg = "; ".join(blockers) if blockers else f"Impossible d'activer le module '{mod}'."
                        results.append({"module": mod, "status": "error", "error": err_msg})
                elif action == "disable":
                    ok = bool(await request.app.module_manager.off_module(mod))
                    if ok:
                        any_changed = True
                        results.append({"module": mod, "status": "disabled"})
                    else:
                        results.append({"module": mod, "status": "error", "error": f"Impossible de désactiver le module '{mod}' (inactif ou requis par un autre module)."})
                elif action == "remove":
                    svc = ModuleService(module=request.module)
                    ok, msg = await svc.remove_module(mod)
                    if ok:
                        any_changed = True
                    results.append({"module": mod, "status": "removed" if ok else "error", "message": msg})
                else:
                    results.append({"module": mod, "status": "error", "error": f"Action inconnue : {action}"})
            except Exception as e:
                results.append({"module": mod, "status": "error", "error": str(e)})

        if any_changed:
            request.app.reload()
            return response.render_json({"success": True, "restarting": True, "results": results})

        first_err = next((r.get("error") or r.get("message") for r in results if r.get("status") == "error"), None)
        return response.render_json(
            {"success": False, "restarting": False, "error": first_err or "Aucun module n'a pu être modifié.", "results": results},
            status_code=400,
        )

    @staticmethod
    async def get_hub_catalog_api(request: Request, response: Response):
        """GET /api/base/modules/hub-catalog — Récupère le catalogue réel depuis Melodi Hub."""
        from base.services.hub_client_service import HubClientService
        category = request.query.get("category")
        search = (request.query.get("search") or "").lower().strip()

        hub_service = HubClientService(request.module)
        store_data = await hub_service.fetch_store()
        if store_data.get("status") == "error":
            return response.render_json({
                "success": False,
                "error": store_data.get("error", "Impossible de contacter Melodi Hub."),
                "hub_url": store_data.get("hub_url"),
                "data": [],
            }, status_code=200)

        raw_modules = store_data.get("modules") or []
        catalog = []
        for mod in raw_modules:
            slug = mod.get("slug") or ""
            name = mod.get("name") or slug
            description = mod.get("description") or ""
            mod_category = mod.get("category") or mod.get("type_distribution") or "standard"
            if category and category != "all" and mod_category != category:
                continue
            if search and search not in name.lower() and search not in slug.lower() and search not in description.lower():
                continue

            publisher = mod.get("publisher") or {}
            commercial = mod.get("commercial") or {}
            catalog.append({
                "module_id": mod.get("module_id"),
                "slug": slug,
                "name": name,
                "category": mod_category,
                "category_label": mod.get("type_distribution", "central").capitalize(),
                "version": mod.get("latest_version") or "1.0.0",
                "author": publisher.get("name") or mod.get("author") or "Éditeur tiers",
                "publisher": publisher,
                "commercial": commercial,
                "documentation_url": mod.get("documentation_url"),
                "support_url": mod.get("support_url"),
                "description": description,
                "icon": mod.get("logo_path") or _url("icons", {"name": "extension", "fill": "#4f46e5"}),
                "installed": request.app.module_manager.isInstall(slug) if slug else False,
                "download_url": mod.get("download_url") or "",
                "signature_hash": mod.get("signature_hash") or "",
                "releases": mod.get("releases") or [],
            })

        return response.render_json({
            "success": True,
            "hub_url": store_data.get("hub_url"),
            "data": catalog,
        })

    @staticmethod
    async def get_updates_api(request: Request, response: Response):
        """GET /api/base/modules/updates — Vérifie les mises à jour réelles Core & Modules via Melodi Hub."""
        from base.services.hub_client_service import HubClientService
        target_platform = request.query.get("target_platform") or request.query.get("platform")
        hub_service = HubClientService(request.module)
        updates_data = await hub_service.check_updates(target_platform=target_platform)

        base_infos = request.app.module_manager.get_module_infos("base") or {}
        current_core = base_infos.get("version") or getattr(request.app.config, "APP_VERSION", "0.1.0")

        if updates_data.get("status") == "error":
            return response.render_json({
                "success": False,
                "error": updates_data.get("error", "Impossible de contacter Melodi Hub."),
                "hub_url": updates_data.get("hub_url"),
                "core": {
                    "current_version": current_core,
                    "latest_version": current_core,
                    "is_up_to_date": True,
                    "is_docker": is_core_update_blocked(request.app),
                    "release_notes": "",
                    "download_url": "",
                    "signature_hash": "",
                },
                "modules": [],
            })

        core_update = updates_data.get("core_update")
        core_releases = updates_data.get("core_releases") or []
        latest_core = (
            (core_update or {}).get("version")
            or (core_releases[0].get("version") if core_releases else None)
            or current_core
        )
        core_info = {
            "current_version": current_core,
            "latest_version": latest_core,
            "is_up_to_date": core_update is None,
            "is_docker": is_core_update_blocked(request.app),
            "release_notes": (core_update or {}).get("release_notes") or "",
            "download_url": (core_update or {}).get("download_url") or "",
            "signature_hash": (core_update or {}).get("signature_hash") or "",
        }

        module_updates = []
        for up in (updates_data.get("module_updates") or []):
            module_updates.append({
                "module": up.get("module_slug") or up.get("name"),
                "module_slug": up.get("module_slug") or up.get("name"),
                "name": up.get("name") or up.get("module_slug"),
                "current": up.get("current_version", "0.0.0"),
                "current_version": up.get("current_version", "0.0.0"),
                "latest": up.get("latest_version", "0.0.0"),
                "latest_version": up.get("latest_version", "0.0.0"),
                "release_notes": up.get("release_notes") or "",
                "download_url": up.get("download_url") or "",
                "signature_hash": up.get("signature_hash") or "",
            })

        return response.render_json({
            "success": True,
            "hub_url": updates_data.get("hub_url"),
            "core": core_info,
            "modules": module_updates,
        })

__all__ = ["ModulesAPIController"]
