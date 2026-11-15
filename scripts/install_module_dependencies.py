#!/usr/bin/env python3
"""
MELODI ERP - Gestionnaire Centralisé de Dépendances Modules (Vendor)
Lit les déclarations 'depends_python' dans infos.json et les requirements.txt des modules,
et les synchronise dans le dossier central /vendor/ ou /vendor/isolated/<module>/.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Ajouter la racine du projet au sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.module.vendor_manager import CentralVendorManager


def main():
    parser = argparse.ArgumentParser(description="Synchronisation et gestion des dépendances modules (Vendor)")
    parser.add_argument("--status", action="store_true", help="Afficher l'état du magasin vendor et des modules")
    parser.add_argument("--clean", action="store_true", help="Nettoyer les paquets orphelins (utilisés par aucun module)")
    parser.add_argument("--module", type=str, default=None, help="Synchroniser un module spécifique uniquement")
    parser.add_argument("--no-install", action="store_true", help="Analyser uniquement sans installer avec pip")
    args = parser.parse_args()

    vendor_mgr = CentralVendorManager.get_instance(PROJECT_ROOT)
    vendor_mgr.init_environment()

    if args.clean:
        print("🧹 Nettoyage des paquets orphelins dans /vendor/...")
        removed = vendor_mgr.clean_orphans()
        if removed:
            print(f"✅ Paquets supprimés : {', '.join(removed)}")
        else:
            print("✨ Aucun paquet orphelin à supprimer.")
        return

    if args.status:
        st = vendor_mgr.get_status()
        print("\n📊 ÉTAT DU MAGASIN VENDOR CENTRALISÉ")
        print(f"Emplacement partagé : {st['vendor_path']}")
        print(f"Emplacement isolé   : {st['isolated_path']}")
        print("\n📦 Paquets Partagés (/vendor/) :")
        if not st["shared_packages"]:
            print("  (aucun paquet)")
        for pkg, data in st["shared_packages"].items():
            used = ", ".join(data.get("used_by", [])) or "aucun (orphelin)"
            print(f"  • {pkg:<20} v{data.get('version', '?'):<10} -> Utilisé par : {used}")

        print("\n🔒 Paquets Isolés (/vendor/isolated/) :")
        if not st["isolated_modules"]:
            print("  (aucun conflit isolé)")
        for mod, pkgs in st["isolated_modules"].items():
            print(f"  • Module [{mod}] :")
            for p, v in pkgs.items():
                print(f"      - {p} (version: {v})")
        print("")
        return

    modules_dir = PROJECT_ROOT / "modules"
    if not modules_dir.is_dir():
        print(f"❌ Le dossier modules n'existe pas : {modules_dir}")
        return

    print("🚀 Démarrage de la synchronisation des dépendances des modules...")

    target_modules = [args.module] if args.module else [
        p.name for p in modules_dir.iterdir()
        if p.is_dir() and not p.name.startswith((".", "_"))
    ]

    auto_install = not args.no_install

    for mod_name in target_modules:
        mod_path = modules_dir / mod_name
        if not mod_path.is_dir():
            print(f"⚠️  Module introuvable : {mod_name}")
            continue

        deps = vendor_mgr.parse_module_dependencies(mod_path)
        if not deps:
            continue

        print(f"📦 Module '{mod_name}' : {len(deps)} dépendance(s) détectée(s) : {', '.join(deps)}")
        res = vendor_mgr.resolve_module_dependencies(mod_name, mod_path, auto_install=auto_install)
        for r in res.get("resolved", []):
            mode = "🟢 Partagé" if "shared" in r["mode"] else "🟡"
            print(f"   [{mode}] {r['name']} v{r.get('version', '?')}")
        for iso in res.get("isolated", []):
            print(f"   [🔒 Isolé] {iso['name']} v{iso.get('version', '?')} -> Conflit résolu en isolation")
        for err in res.get("errors", []):
            print(f"   [❌ Erreur] {err['dep']} : {err['error']}")

    print("👋 Synchronisation terminée.")


if __name__ == "__main__":
    main()
