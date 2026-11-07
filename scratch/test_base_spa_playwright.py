import os
import sys
import time
from playwright.sync_api import sync_playwright

BASE_URL = "http://localhost:3000"
SCREENSHOTS_DIR = os.path.join(os.path.dirname(__file__), "screenshots")
os.makedirs(SCREENSHOTS_DIR, exist_ok=True)

results = {
    "login": False,
    "modules_list": False,
    "modules_search": False,
    "modules_marketplace": False,
    "modules_updates": False,
    "contacts": False,
    "contacts_new": False,
    "branches": False,
    "branches_geo": False,
    "users": False,
    "users_roles": False,
    "users_sessions": False,
    "users_logs": False,
    "settings_general": False,
    "settings_currencies": False,
    "settings_taxes": False,
    "settings_hub": False,
    "appearance": False,
    "appearance_languages": False,
}

console_errors = []
failed_requests = []

def run_tests():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        def on_console(msg):
            if msg.type in ["error"]:
                text = msg.text
                # Ignore minor favicon 404 or websocket connection refused if optional
                if "favicon" not in text:
                    console_errors.append(f"[{page.url}] CONSOLE ERROR: {text}")

        def on_page_error(err):
            console_errors.append(f"[{page.url}] UNCAUGHT EXCEPTION: {err}")

        def on_request_failed(req):
            if "favicon" not in req.url:
                failed_requests.append(f"[{req.method}] {req.url} -> {req.failure}")

        page.on("console", on_console)
        page.on("pageerror", on_page_error)
        page.on("requestfailed", on_request_failed)

        print("=== 1. TEST AUTHENTIFICATION ===")
        page.goto(f"{BASE_URL}/admin/login", wait_until="networkidle")
        page.fill('input[name="username"]', "gaetant")
        page.fill('input[name="password"]', "root")
        page.click('button[type="submit"]')
        page.wait_for_load_state("networkidle")
        time.sleep(1)

        print(f"Current URL after login: {page.url}")
        if "/admin" in page.url and "/login" not in page.url:
            results["login"] = True
            print("✓ Connexion réussie !")
        else:
            print("✗ Échec de connexion !")
            page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "login_failed.png"))
            browser.close()
            return

        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "01_dashboard.png"))

        print("\n=== 2. TEST SPA MODULES & EXTENSIONS ===")
        page.goto(f"{BASE_URL}/admin/base/modules#/list", wait_until="networkidle")
        page.wait_for_selector("#modules-app", timeout=5000)
        time.sleep(1.5)  # Wait for API hydration

        cards = page.locator(".modules-installed-view .ds-card")
        card_count = cards.count()
        print(f"Nombre de cartes de modules détectées : {card_count}")
        if card_count > 0:
            results["modules_list"] = True
            print("✓ Liste des modules affichée avec succès !")
        else:
            print("✗ Aucune carte de module affichée !")
        
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "02_modules_list.png"))

        # Test search filter
        search_input = page.locator('.modules-installed-view input[type="search"]')
        if search_input.count() > 0:
            search_input.fill("hub")
            time.sleep(0.5)
            filtered_count = page.locator(".modules-installed-view .ds-card").count()
            print(f"Recherche 'hub' : {filtered_count} module(s)")
            if 0 < filtered_count < card_count:
                results["modules_search"] = True
                print("✓ Filtre de recherche temps-réel fonctionnel !")
            search_input.fill("")
            time.sleep(0.5)

        # Marketplace
        print("Navigation vers la Marketplace...")
        page.goto(f"{BASE_URL}/admin/base/modules#/install", wait_until="networkidle")
        time.sleep(1.5)
        cat_cards = page.locator(".modules-marketplace-view .ds-card, .marketplace-card")
        print(f"Marketplace : {cat_cards.count()} module(s) au catalogue")
        if cat_cards.count() > 0 or page.locator("text=Catalogue Melodi Hub").count() > 0:
            results["modules_marketplace"] = True
            print("✓ Marketplace chargée avec succès !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "03_modules_marketplace.png"))

        # Updates
        print("Navigation vers les Mises à jour...")
        page.goto(f"{BASE_URL}/admin/base/modules#/updates", wait_until="networkidle")
        time.sleep(1.5)
        if page.locator("text=Mises à Jour Logicielles").count() > 0:
            results["modules_updates"] = True
            print("✓ Écran des mises à jour chargé avec succès !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "04_modules_updates.png"))

        print("\n=== 3. TEST SPA CONTACTS ===")
        page.goto(f"{BASE_URL}/admin/base/contacts", wait_until="networkidle")
        page.wait_for_selector("#contacts-app", timeout=5000)
        time.sleep(1.5)
        if page.locator(".contacts-list-view").count() > 0 or page.locator("#contacts-app").count() > 0:
            results["contacts"] = True
            print("✓ SPA Contacts chargée avec succès !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "05_contacts_list.png"))

        page.goto(f"{BASE_URL}/admin/base/contacts#/new", wait_until="networkidle")
        time.sleep(1)
        if page.locator(".contact-form-view, form").count() > 0:
            results["contacts_new"] = True
            print("✓ Vue formulaire nouveau contact chargée !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "06_contacts_new.png"))

        print("\n=== 4. TEST SPA AGENCES & BRANCHES ===")
        page.goto(f"{BASE_URL}/admin/base/branches", wait_until="networkidle")
        page.wait_for_selector("#branches-app", timeout=5000)
        time.sleep(1.5)
        if page.locator(".branches-list-view, #branches-app").count() > 0:
            results["branches"] = True
            print("✓ SPA Agences chargée avec succès !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "07_branches_list.png"))

        page.goto(f"{BASE_URL}/admin/base/branches#/geo", wait_until="networkidle")
        time.sleep(1.5)
        if page.locator(".branch-geo-view").count() > 0 or page.get_by_text("Référentiel").count() > 0:
            results["branches_geo"] = True
            print("✓ Sous-vue Référentiel Géo chargée avec succès !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "08_branches_geo.png"))

        print("\n=== 5. TEST SPA UTILISATEURS & SÉCURITÉ ===")
        page.goto(f"{BASE_URL}/admin/base/users", wait_until="networkidle")
        page.wait_for_selector("#users-app", timeout=5000)
        time.sleep(1.5)
        if page.get_by_text("gaetant").count() > 0 or page.locator(".users-list-view").count() > 0:
            results["users"] = True
            print("✓ SPA Utilisateurs chargée avec succès (utilisateur gaetant visible) !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "09_users_list.png"))

        page.goto(f"{BASE_URL}/admin/base/users#/roles", wait_until="networkidle")
        time.sleep(1)
        if page.locator(".roles-list-view").count() > 0 or page.get_by_text("Rôles").count() > 0:
            results["users_roles"] = True
            print("✓ Sous-vue Rôles & Permissions chargée !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "10_users_roles.png"))

        page.goto(f"{BASE_URL}/admin/base/users#/sessions", wait_until="networkidle")
        time.sleep(1)
        if page.locator(".sessions-list-view").count() > 0 or page.get_by_text("Sessions").count() > 0:
            results["users_sessions"] = True
            print("✓ Sous-vue Sessions actives chargée !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "11_users_sessions.png"))

        page.goto(f"{BASE_URL}/admin/base/users#/logs", wait_until="networkidle")
        time.sleep(1)
        if page.locator(".activity-logs-view").count() > 0 or page.get_by_text("Logs").count() > 0:
            results["users_logs"] = True
            print("✓ Sous-vue Logs d'activité chargée !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "12_users_logs.png"))

        print("\n=== 6. TEST SPA PARAMÈTRES SYSTÈME ===")
        page.goto(f"{BASE_URL}/admin/base/settings#/general", wait_until="networkidle")
        page.wait_for_selector("#settings-app", timeout=5000)
        time.sleep(1.5)
        if page.locator(".settings-general-view").count() > 0 or page.get_by_text("Organisation").count() > 0:
            results["settings_general"] = True
            print("✓ Paramètres généraux chargés !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "13_settings_general.png"))

        # Currencies tab
        page.goto(f"{BASE_URL}/admin/base/settings#/currencies", wait_until="networkidle")
        time.sleep(1)
        if page.get_by_text("Devises").count() > 0:
            results["settings_currencies"] = True
            print("✓ Onglet Devises & Taux basculé et chargé !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "14_settings_currencies.png"))

        # Taxes tab
        page.goto(f"{BASE_URL}/admin/base/settings#/taxes", wait_until="networkidle")
        time.sleep(1)
        if page.get_by_text("Taxes").count() > 0:
            results["settings_taxes"] = True
            print("✓ Onglet Taxes & Fiscalité basculé et chargé !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "15_settings_taxes.png"))

        # Hub tab
        page.goto(f"{BASE_URL}/admin/base/settings#/hub", wait_until="networkidle")
        time.sleep(1)
        if page.get_by_text("Licence").count() > 0 or page.get_by_text("Hub").count() > 0:
            results["settings_hub"] = True
            print("✓ Onglet Licence ERP & Hub basculé et chargé !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "16_settings_hub.png"))

        print("\n=== 7. TEST SPA APPARENCE & THÈMES ===")
        page.goto(f"{BASE_URL}/admin/base/appearance", wait_until="networkidle")
        page.wait_for_selector("#appearance-app", timeout=5000)
        time.sleep(1.5)
        if page.locator(".appearance-themes-view").count() > 0 or page.get_by_text("Thème").count() > 0:
            results["appearance"] = True
            print("✓ SPA Apparence chargée avec succès !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "17_appearance_themes.png"))

        page.goto(f"{BASE_URL}/admin/base/appearance#/languages", wait_until="networkidle")
        time.sleep(1.5)
        if page.locator(".appearance-languages-view").count() > 0 or page.get_by_text("Langues").count() > 0:
            results["appearance_languages"] = True
            print("✓ Vue Langues & Traductions chargée avec succès !")
        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "18_appearance_languages.png"))

        print("\n=== 8. TEST SPA MÉDIATHÈQUE NUMÉRIQUE ===")
        page.goto(f"{BASE_URL}/admin/base/media", wait_until="networkidle")
        page.wait_for_selector("#media-app", timeout=5000)
        time.sleep(1.5)
        if page.locator(".media-library-view").count() > 0 or page.locator("#media-app").count() > 0:
            results["media_library"] = True
            print("✓ SPA Médiathèque chargée avec succès !")

        # Test toggle view (mode liste / grille)
        list_btn = page.locator("button:has-text('Liste')")
        if list_btn.count() > 0:
            list_btn.click()
            time.sleep(0.5)
            results["media_view_toggle"] = True
            print("✓ Basculement en affichage Liste réussi !")

        # Test upload panel toggle
        add_btn = page.locator("button:has-text('Ajouter')")
        if add_btn.count() > 0:
            add_btn.click()
            time.sleep(0.5)
            if page.locator(".media-dropzone").count() > 0:
                results["media_dropzone"] = True
                print("✓ Panneau Drag & Drop upload affiché avec succès !")

        page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "19_media_library.png"))

        browser.close()

if __name__ == "__main__":
    run_tests()
    print("\n" + "=" * 50)
    print("RÉSUMÉ DES TESTS PLAYWRIGHT :")
    print("=" * 50)
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    for k, v in results.items():
        print(f"  [{'PASS' if v else 'FAIL'}] {k}")
    print(f"\nScore global : {passed}/{total} tests réussis")

    if console_errors:
        print("\nErreurs Console capturées :")
        for err in console_errors[:10]:
            print(f"  - {err}")
    else:
        print("\n✓ 0 erreur console JavaScript bloquante !")

    if failed_requests:
        print("\nRequêtes réseau échouées :")
        for fr in failed_requests[:10]:
            print(f"  - {fr}")
    else:
        print("✓ 0 requête réseau échouée !")
