import { chromium } from 'playwright';
import * as fs from 'fs';
import * as path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const BASE_URL = 'http://localhost:3000';
const SCREENSHOTS_DIR = path.join(__dirname, 'screenshots');
if (!fs.existsSync(SCREENSHOTS_DIR)) {
  fs.mkdirSync(SCREENSHOTS_DIR, { recursive: true });
}

const results = {
  login: false,
  modules_list: false,
  modules_search: false,
  modules_marketplace: false,
  modules_updates: false,
  contacts: false,
  contacts_new: false,
  branches: false,
  branches_geo: false,
  users: false,
  users_roles: false,
  users_sessions: false,
  users_logs: false,
  settings_general: false,
  settings_currencies: false,
  settings_taxes: false,
  settings_hub: false,
  appearance: false,
  appearance_languages: false,
  media_library: false,
  media_view_toggle: false,
  media_dropzone: false
};

const console_errors = [];
const failed_requests = [];

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function runTests() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: '/usr/bin/google-chrome',
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage']
  });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      const text = msg.text();
      if (!text.includes('favicon')) {
        console_errors.push(`[${page.url()}] CONSOLE ERROR: ${text}`);
      }
    }
  });

  page.on('pageerror', (err) => {
    console_errors.push(`[${page.url()}] UNCAUGHT EXCEPTION: ${err}`);
  });

  page.on('requestfailed', (req) => {
    if (!req.url().includes('favicon')) {
      failed_requests.push(`[${req.method()}] ${req.url()} -> ${req.failure()?.errorText}`);
    }
  });

  console.log('=== 1. TEST AUTHENTIFICATION ===');
  await page.goto(`${BASE_URL}/admin/login`, { waitUntil: 'networkidle' });
  await page.fill('input[name="username"]', 'gaetant');
  await page.fill('input[name="password"]', 'root');
  await page.click('button[type="submit"]');
  await page.waitForLoadState('networkidle');
  await sleep(1000);

  console.log(`Current URL after login: ${page.url()}`);
  if (page.url().includes('/admin') && !page.url().includes('/login')) {
    results.login = true;
    console.log('✓ Connexion réussie !');
  } else {
    console.log('✗ Échec de connexion !');
    await page.screenshot({ path: path.join(SCREENSHOTS_DIR, 'login_failed.png') });
    await browser.close();
    return;
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '01_dashboard.png') });

  console.log('\n=== 2. TEST SPA MODULES & EXTENSIONS ===');
  await page.goto(`${BASE_URL}/admin/base/modules#/list`, { waitUntil: 'networkidle' });
  await page.waitForSelector('#modules-app', { timeout: 5000 });
  await sleep(1500);

  let cards = page.locator('.modules-installed-view .ds-card');
  let cardCount = await cards.count();
  console.log(`Nombre de cartes de modules détectées : ${cardCount}`);
  if (cardCount > 0) {
    results.modules_list = true;
    console.log('✓ Liste des modules affichée avec succès !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '02_modules_list.png') });

  // Test search filter
  const searchInput = page.locator('.modules-installed-view input[type="search"]');
  if (await searchInput.count() > 0) {
    await searchInput.fill('hub');
    await sleep(500);
    const filteredCount = await page.locator('.modules-installed-view .ds-card').count();
    console.log(`Recherche 'hub' : ${filteredCount} module(s)`);
    if (filteredCount > 0 && filteredCount < cardCount) {
      results.modules_search = true;
      console.log('✓ Filtre de recherche temps-réel fonctionnel !');
    }
    await searchInput.fill('');
    await sleep(500);
  }

  // Marketplace
  console.log('Navigation vers la Marketplace...');
  await page.goto(`${BASE_URL}/admin/base/modules#/install`, { waitUntil: 'networkidle' });
  await sleep(1500);
  const catCards = page.locator('.modules-marketplace-view .ds-card, .marketplace-card');
  const catCount = await catCards.count();
  console.log(`Marketplace : ${catCount} module(s) au catalogue`);
  if (catCount > 0 || (await page.locator('text=Catalogue Melodi Hub').count()) > 0) {
    results.modules_marketplace = true;
    console.log('✓ Marketplace chargée avec succès !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '03_modules_marketplace.png') });

  // Updates
  console.log('Navigation vers les Mises à jour...');
  await page.goto(`${BASE_URL}/admin/base/modules#/updates`, { waitUntil: 'networkidle' });
  await sleep(1500);
  if ((await page.locator('text=Mises à Jour Logicielles').count()) > 0) {
    results.modules_updates = true;
    console.log('✓ Écran des mises à jour chargé avec succès !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '04_modules_updates.png') });

  console.log('\n=== 3. TEST SPA CONTACTS ===');
  await page.goto(`${BASE_URL}/admin/base/contacts`, { waitUntil: 'networkidle' });
  await page.waitForSelector('#contacts-app', { timeout: 5000 });
  await sleep(1500);
  if ((await page.locator('.contacts-list-view, #contacts-app').count()) > 0) {
    results.contacts = true;
    console.log('✓ SPA Contacts chargée avec succès !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '05_contacts_list.png') });

  await page.goto(`${BASE_URL}/admin/base/contacts#/new`, { waitUntil: 'networkidle' });
  await sleep(1000);
  if ((await page.locator('.contact-form-view, form').count()) > 0) {
    results.contacts_new = true;
    console.log('✓ Vue formulaire nouveau contact chargée !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '06_contacts_new.png') });

  console.log('\n=== 4. TEST SPA AGENCES & BRANCHES ===');
  await page.goto(`${BASE_URL}/admin/base/branches`, { waitUntil: 'networkidle' });
  await page.waitForSelector('#branches-app', { timeout: 5000 });
  await sleep(1500);
  if ((await page.locator('.branches-list-view, #branches-app').count()) > 0) {
    results.branches = true;
    console.log('✓ SPA Agences chargée avec succès !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '07_branches_list.png') });

  await page.goto(`${BASE_URL}/admin/base/branches#/geo`, { waitUntil: 'networkidle' });
  await sleep(1500);
  if ((await page.locator('.branch-geo-view').count()) > 0 || (await page.getByText('Référentiel').count()) > 0) {
    results.branches_geo = true;
    console.log('✓ Sous-vue Référentiel Géo chargée avec succès !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '08_branches_geo.png') });

  console.log('\n=== 5. TEST SPA UTILISATEURS & SÉCURITÉ ===');
  await page.goto(`${BASE_URL}/admin/base/users`, { waitUntil: 'networkidle' });
  await page.waitForSelector('#users-app', { timeout: 5000 });
  await sleep(1500);
  if ((await page.locator('.users-list-view').count()) > 0 || (await page.getByText('Utilisateurs').count()) > 0) {
    results.users = true;
    console.log('✓ Vue Utilisateurs chargée avec succès !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '09_users_list.png') });

  await page.goto(`${BASE_URL}/admin/base/users#/roles`, { waitUntil: 'networkidle' });
  await sleep(1500);
  if ((await page.locator('.roles-list-view').count()) > 0 || (await page.getByText('Rôles').count()) > 0) {
    results.users_roles = true;
    console.log('✓ Vue Rôles & Permissions chargée avec succès !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '10_users_roles.png') });

  await page.goto(`${BASE_URL}/admin/base/users#/sessions`, { waitUntil: 'networkidle' });
  await sleep(1500);
  if ((await page.locator('.sessions-list-view').count()) > 0 || (await page.getByText('Sessions').count()) > 0) {
    results.users_sessions = true;
    console.log('✓ Vue Sessions actives chargée avec succès !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '11_users_sessions.png') });

  await page.goto(`${BASE_URL}/admin/base/users#/logs`, { waitUntil: 'networkidle' });
  await sleep(1500);
  if ((await page.locator('.audit-logs-view').count()) > 0 || (await page.getByText('Audit').count()) > 0) {
    results.users_logs = true;
    console.log('✓ Vue Journal d\'Audit chargée avec succès !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '12_users_logs.png') });

  console.log('\n=== 6. TEST SPA PARAMÈTRES SYSTÈME ===');
  await page.goto(`${BASE_URL}/admin/base/settings`, { waitUntil: 'networkidle' });
  await page.waitForSelector('#settings-app', { timeout: 5000 });
  await sleep(1500);
  if ((await page.locator('.settings-general-view').count()) > 0 || (await page.getByText('Paramètres').count()) > 0) {
    results.settings_general = true;
    console.log('✓ SPA Paramètres Système chargée avec succès !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '13_settings_general.png') });

  await page.goto(`${BASE_URL}/admin/base/settings#/currencies`, { waitUntil: 'networkidle' });
  await sleep(1000);
  if ((await page.getByText('Devises').count()) > 0) {
    results.settings_currencies = true;
    console.log('✓ Onglet Devises & Taux basculé et chargé !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '14_settings_currencies.png') });

  await page.goto(`${BASE_URL}/admin/base/settings#/taxes`, { waitUntil: 'networkidle' });
  await sleep(1000);
  if ((await page.getByText('Taxes').count()) > 0) {
    results.settings_taxes = true;
    console.log('✓ Onglet Taxes & Fiscalité basculé et chargé !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '15_settings_taxes.png') });

  await page.goto(`${BASE_URL}/admin/base/settings#/hub`, { waitUntil: 'networkidle' });
  await sleep(1000);
  if ((await page.getByText('Licence').count()) > 0 || (await page.getByText('Hub').count()) > 0) {
    results.settings_hub = true;
    console.log('✓ Onglet Licence ERP & Hub basculé et chargé !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '16_settings_hub.png') });

  console.log('\n=== 7. TEST SPA APPARENCE & THÈMES ===');
  await page.goto(`${BASE_URL}/admin/base/appearance`, { waitUntil: 'networkidle' });
  await page.waitForSelector('#appearance-app', { timeout: 5000 });
  await sleep(1500);
  if ((await page.locator('.appearance-themes-view').count()) > 0 || (await page.getByText('Thème').count()) > 0) {
    results.appearance = true;
    console.log('✓ SPA Apparence chargée avec succès !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '17_appearance_themes.png') });

  await page.goto(`${BASE_URL}/admin/base/appearance#/languages`, { waitUntil: 'networkidle' });
  await sleep(1500);
  if ((await page.locator('.appearance-languages-view').count()) > 0 || (await page.getByText('Langues').count()) > 0) {
    results.appearance_languages = true;
    console.log('✓ Vue Langues & Traductions chargée avec succès !');
  }
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '18_appearance_languages.png') });

  console.log('\n=== 8. TEST SPA MÉDIATHÈQUE NUMÉRIQUE ===');
  await page.goto(`${BASE_URL}/admin/base/media`, { waitUntil: 'networkidle' });
  await page.waitForSelector('#media-app', { timeout: 5000 });
  await sleep(1500);
  if ((await page.locator('.media-library-view, #media-app').count()) > 0) {
    results.media_library = true;
    console.log('✓ SPA Médiathèque chargée avec succès !');
  }

  // Test toggle view (mode liste / grille)
  const listBtn = page.locator('button[title="Vue Liste"]');
  if ((await listBtn.count()) > 0) {
    await listBtn.click();
    await sleep(500);
    results.media_view_toggle = true;
    console.log('✓ Basculement en affichage Liste réussi !');
  }

  // Test upload panel toggle
  const addBtn = page.locator('.media-library-view button.ds-btn-primary');
  if ((await addBtn.count()) > 0) {
    await addBtn.first().click();
    await sleep(800);
    if ((await page.locator('.media-dropzone').count()) > 0) {
      results.media_dropzone = true;
      console.log('✓ Panneau Drag & Drop upload affiché avec succès !');
    }
  }

  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '19_media_library.png') });

  await browser.close();

  console.log('\n' + '='.repeat(50));
  console.log('RÉSUMÉ DES TESTS PLAYWRIGHT :');
  console.log('='.repeat(50));
  const passed = Object.values(results).filter(Boolean).length;
  const total = Object.keys(results).length;
  for (const [k, v] of Object.entries(results)) {
    console.log(`  [${v ? 'PASS' : 'FAIL'}] ${k}`);
  }
  console.log(`\nScore global : ${passed}/${total} tests réussis`);

  if (console_errors.length > 0) {
    console.log('\nErreurs Console capturées :');
    for (const err of console_errors.slice(0, 10)) {
      console.log(`  - ${err}`);
    }
  } else {
    console.log('\n✓ 0 erreur console JavaScript bloquante !');
  }

  if (failed_requests.length > 0) {
    console.log('\nRequêtes réseau échouées :');
    for (const fr of failed_requests.slice(0, 10)) {
      console.log(`  - ${fr}`);
    }
  } else {
    console.log('✓ 0 requête réseau échouée !');
  }
}

runTests().catch((err) => {
  console.error('Fatal error during test run:', err);
  process.exit(1);
});
