/**
 * MELODI ERP — Extensible Spotlight Command Palette (GitHub + Apple HIG style)
 *
 * Fonctionnalités :
 * - Modes : '' (Tout), '>' (Commandes), '/' (Aller à), 'query:' (Recherche ciblée module[.filtre]), '?' (Aide)
 * - Syntaxe ciblée : `query:<module>[.<filtre>] <terme>` (ex. `query:base.user dupont`) -> 0 fan-out DB
 * - Autocomplétion instantanée des cibles et filtres enregistrés par les modules (Tab / Entrée / Clic)
 * - Raccourcis clavier :
 *     - Ctrl+K / Cmd+K : ouvrir Spotlight
 *     - Ctrl+K + Q (maintenu ou Ctrl+K puis Ctrl+Q) : ouvrir directement en mode `query:`
 *     - Ctrl+K + C (maintenu ou Ctrl+K puis Ctrl+C, ou Ctrl+Shift+P) : ouvrir directement en mode `> `
 * - Sous-pages empilables (Breadcrumb + Backspace)
 * - API publique frontend : window.melodi.spotlight.{open, close, registerCommands, registerProvider, unregister, invalidateCatalog}
 */

export type SpotlightMode = '' | '>' | '/' | 'query:' | '?';
export type SpotlightActionType = 'navigate' | 'api_post' | 'js_event' | 'subpage' | 'callback';

export interface SpotlightItem {
  id: string;
  module?: string;
  title: string;
  subtitle?: string;
  badge?: string;
  icon?: string;
  mode?: SpotlightMode;
  category?: string;
  keywords?: string[];
  action_type: SpotlightActionType;
  url?: string | null;
  confirm_message?: string | null;
  event_name?: string | null;
  event_detail?: Record<string, unknown>;
  children?: SpotlightItem[];
  shortcut?: string | null;
  priority?: number;
  run?: () => void | Promise<void>;
}

export interface SpotlightProviderMeta {
  id: string;
  target: string;
  module: string;
  filter_name?: string | null;
  label: string;
  description?: string;
  icon?: string;
  placeholder?: string;
  see_all_url_template?: string | null;
  see_all_label?: string | null;
  priority?: number;
}

export interface SpotlightFrontendProvider {
  id: string;
  scopeId?: string;
  module: string;
  filterName?: string;
  label: string;
  description?: string;
  icon?: string;
  priority?: number;
  search: (query: string, context: { path: string; target: string }) => Promise<SpotlightItem[]> | SpotlightItem[];
}

export interface SpotlightPublicAPI {
  open: (initialQuery?: string) => void;
  close: () => void;
  registerCommands: (scopeId: string, commands: SpotlightItem[]) => () => void;
  registerProvider: (provider: SpotlightFrontendProvider) => () => void;
  unregister: (scopeId: string) => void;
  invalidateCatalog: () => void;
}

interface RecentEntry {
  id: string;
  title: string;
  subtitle?: string;
  icon?: string;
  url?: string | null;
  mode?: SpotlightMode;
  badge?: string;
}

interface CatalogResponse {
  success?: boolean;
  commands?: SpotlightItem[];
  providers?: SpotlightProviderMeta[];
}

interface QueryResponse {
  success?: boolean;
  items?: SpotlightItem[];
  took_ms?: number;
  cached?: boolean;
}

interface ParsedInput {
  mode: SpotlightMode;
  term: string;
  queryTarget: string;
  queryHasSpace: boolean;
}

type MelodiGlobal = {
  api?: {
    get: <T = unknown>(url: string) => Promise<T>;
    post: <T = unknown>(url: string, body?: unknown) => Promise<T>;
  };
  toast?: (message: string, type?: string) => void;
  announce?: (message: string, politeness?: 'polite' | 'assertive') => void;
  spotlight?: SpotlightPublicAPI;
};

const RECENTS_STORAGE_KEY = 'melodi_spotlight_recents_v1';
const MAX_RECENTS = 5;

function isEditableElement(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  if (!el) return false;
  const tag = (el.tagName || '').toUpperCase();
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return true;
  if (el.isContentEditable) return true;
  return Boolean(el.closest('[contenteditable="true"]'));
}

function getMelodi(): MelodiGlobal {
  const w = window as unknown as { melodi?: MelodiGlobal };
  if (!w.melodi) w.melodi = {};
  return w.melodi;
}

function normalizeText(value: string): string {
  return (value || '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .trim();
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function highlightMatch(text: string, rawQuery: string): string {
  const q = rawQuery.trim();
  if (!q) return escapeHtml(text);
  const normText = normalizeText(text);
  const normQ = normalizeText(q);
  const idx = normText.indexOf(normQ);
  if (idx === -1) return escapeHtml(text);
  const before = escapeHtml(text.slice(0, idx));
  const match = escapeHtml(text.slice(idx, idx + q.length));
  const after = escapeHtml(text.slice(idx + q.length));
  return `${before}<mark class="ds-cmdk-mark">${match}</mark>${after}`;
}

function scoreItem(item: SpotlightItem, normQuery: string): number {
  if (!normQuery) return (item.priority ?? 50);
  const title = normalizeText(item.title);
  const subtitle = normalizeText(item.subtitle || '');
  const keywords = normalizeText((item.keywords || []).join(' '));
  const url = normalizeText(item.url || '');
  const category = normalizeText(item.category || '');
  const hay = `${title} ${subtitle} ${keywords} ${url} ${category}`;

  const terms = normQuery.split(/\s+/).filter(Boolean);
  if (!terms.every((t) => hay.includes(t))) {
    let ti = 0;
    for (let i = 0; i < normQuery.length; i++) {
      ti = title.indexOf(normQuery[i], ti);
      if (ti === -1) return -1;
      ti++;
    }
    return 10 + (item.priority ?? 50) * 0.1;
  }

  let score = (item.priority ?? 50) * 0.25;
  if (title === normQuery) score += 120;
  else if (title.startsWith(normQuery)) score += 90;
  else if (title.includes(normQuery)) score += 65;
  else if (keywords.includes(normQuery)) score += 45;
  else score += 25;
  return score;
}

function loadRecents(): RecentEntry[] {
  try {
    const raw = localStorage.getItem(RECENTS_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.slice(0, MAX_RECENTS) : [];
  } catch {
    return [];
  }
}

function saveRecent(item: SpotlightItem): void {
  if (
    item.action_type === 'subpage' ||
    item.id.startsWith('help:') ||
    item.id.startsWith('query-target:')
  ) {
    return;
  }
  try {
    const current = loadRecents().filter((r) => r.id !== item.id);
    current.unshift({
      id: item.id,
      title: item.title,
      subtitle: item.subtitle,
      icon: item.icon,
      url: item.url,
      mode: item.mode,
      badge: item.badge || item.category,
    });
    localStorage.setItem(RECENTS_STORAGE_KEY, JSON.stringify(current.slice(0, MAX_RECENTS)));
  } catch {
    // Ignore storage quota errors
  }
}

function providerTargetKey(p: SpotlightFrontendProvider): string {
  const mod = p.module.trim().toLowerCase();
  return p.filterName ? `${mod}.${p.filterName.trim().toLowerCase()}` : mod;
}

export function initSpotlight(): void {
  const backdrop = document.getElementById('melodiCommandPalette') as HTMLElement | null;
  const trigger = document.getElementById('cmdkTrigger') as HTMLButtonElement | null;
  const input = document.getElementById('cmdkInput') as HTMLInputElement | null;
  const resultsEl = document.getElementById('cmdkResults') as HTMLElement | null;
  const closeBtn = document.getElementById('cmdkCloseBtn') as HTMLButtonElement | null;
  const shortcutBadge = document.getElementById('cmdkShortcutBadge') as HTMLElement | null;
  const breadcrumbEl = document.getElementById('cmdkBreadcrumb') as HTMLElement | null;
  const spinnerEl = document.getElementById('cmdkSpinner') as HTMLElement | null;
  const modesBar = document.getElementById('cmdkModes') as HTMLElement | null;

  if (!backdrop || !input || !resultsEl) return;

  const isMac = /Mac|iPhone|iPad|iPod/i.test(navigator.platform || navigator.userAgent);
  const modSymbol = isMac ? '⌘' : 'Ctrl+';
  if (shortcutBadge) {
    shortcutBadge.textContent = isMac ? '⌘K' : 'Ctrl K';
  }

  const labels = {
    nav: backdrop.dataset.groupNav || 'Navigation',
    actions: backdrop.dataset.groupActions || 'Commandes',
    recents: backdrop.dataset.groupRecents || 'Récents',
    targets: backdrop.dataset.groupTargets || 'Modules & Filtres (query:)',
    help: backdrop.dataset.groupHelp || 'Aide & Raccourcis',
    empty: backdrop.dataset.empty || 'Aucun résultat trouvé',
    placeholder: input.getAttribute('placeholder') || 'Tapez query:module.filtre, > commande ou / aller à...',
    branchDesc: backdrop.dataset.actionBranchDesc || 'Sélectionner la succursale active',
    toggleSidebar: backdrop.dataset.actionSidebar || 'Basculer la barre latérale',
    toggleSidebarDesc: backdrop.dataset.actionSidebarDesc || 'Afficher ou masquer le menu de gauche',
    helpQueryTitle: backdrop.dataset.helpQueryTitle || 'query:<module>[.<filtre>] <terme>',
    helpQueryDesc: backdrop.dataset.helpQueryDesc || 'Rechercher dans un module précis (ex: query:base.user dupont)',
    helpCmdTitle: backdrop.dataset.helpCmdTitle || '> Commandes',
    helpCmdDesc: backdrop.dataset.helpCmdDesc || 'Exécuter une action rapide ou une commande de module',
    helpNavTitle: backdrop.dataset.helpNavTitle || '/ Aller à',
    helpNavDesc: backdrop.dataset.helpNavDesc || 'Naviguer directement vers un module ou un écran',
    helpAllTitle: backdrop.dataset.helpAllTitle || 'Tout (recherche locale)',
    helpAllDesc: backdrop.dataset.helpAllDesc || 'Récents, écrans et commandes sans requête serveur',
    allModuleFilters: backdrop.dataset.allModuleFilters || 'Rechercher dans tous les filtres du module',
    toastDone: backdrop.dataset.toastDone || 'effectué',
    toastError: backdrop.dataset.toastError || 'Erreur lors de la commande',
    toastNetwork: backdrop.dataset.toastNetwork || 'Erreur réseau lors de la commande',
  };

  const icons = {
    nav: backdrop.dataset.iconNav || '/static_base_icons?name=arrow_forward',
    search: '/static_base_icons?name=search',
    profile: backdrop.dataset.iconProfile || '/static_base_icons?name=person',
    branch: backdrop.dataset.iconBranch || '/static_base_icons?name=corporate_fare',
    logout: backdrop.dataset.iconLogout || '/static_base_icons?name=logout',
    help: backdrop.dataset.iconHelp || '/static_base_icons?name=help_outline',
    recent: backdrop.dataset.iconRecent || '/static_base_icons?name=history',
  };

  // État interne
  let backendCatalogLoaded = false;
  let backendCommands: SpotlightItem[] = [];
  let backendProviders: SpotlightProviderMeta[] = [];
  const spaCommandsByScope = new Map<string, SpotlightItem[]>();
  const frontendProviders = new Map<string, SpotlightFrontendProvider>();
  let dynamicItems: SpotlightItem[] = [];
  let visibleItems: SpotlightItem[] = [];
  let activeIndex = 0;
  let lastFocused: HTMLElement | null = null;
  let subpageStack: SpotlightItem[] = [];
  let debounceTimer: number | null = null;
  let activeAbort: AbortController | null = null;

  window.addEventListener('melodi:set-theme', (evt: Event) => {
    const detail = (evt as CustomEvent<{ theme?: string }>).detail;
    const setThemeFn = (window as unknown as { setDsTheme?: (name: string) => void }).setDsTheme;
    if (detail?.theme && typeof setThemeFn === 'function') {
      setThemeFn(detail.theme);
    }
  });

  async function ensureBackendCatalog(): Promise<void> {
    if (backendCatalogLoaded) return;
    try {
      const melodi = getMelodi();
      const res = melodi.api
        ? await melodi.api.get<CatalogResponse>('/api/base/spotlight/catalog')
        : ((await (await fetch('/api/base/spotlight/catalog')).json()) as CatalogResponse);
      if (res?.success) {
        if (Array.isArray(res.commands)) backendCommands = res.commands;
        if (Array.isArray(res.providers)) backendProviders = res.providers;
        backendCatalogLoaded = true;
      }
    } catch {
      // Dégradation gracieuse : les commandes locales & sidebar restent disponibles
    }
  }

  function getAllProviderMetas(): SpotlightProviderMeta[] {
    const map = new Map<string, SpotlightProviderMeta>();
    backendProviders.forEach((p) => map.set(p.target, p));
    frontendProviders.forEach((fp) => {
      const target = providerTargetKey(fp);
      if (!map.has(target)) {
        map.set(target, {
          id: fp.id,
          target,
          module: fp.module,
          filter_name: fp.filterName || null,
          label: fp.label,
          description: fp.description,
          icon: fp.icon || icons.search,
          priority: fp.priority ?? 50,
        });
      }
    });
    return Array.from(map.values()).sort((a, b) => (b.priority ?? 50) - (a.priority ?? 50));
  }

  function collectSidebarAndLocalItems(): SpotlightItem[] {
    const items: SpotlightItem[] = [];
    const seenUrls = new Set<string>();

    const sidebarLinks = document.querySelectorAll(
      '#admin-sidebar a.nav-link[href], #mobileSidebar a.nav-link[href]'
    );
    sidebarLinks.forEach((el) => {
      const link = el as HTMLAnchorElement;
      const href = (link.getAttribute('href') || '').trim();
      if (!href || href === '#' || href.startsWith('#') || link.getAttribute('data-bs-toggle') === 'collapse') {
        return;
      }
      if (seenUrls.has(href)) return;
      seenUrls.add(href);

      const text = (link.textContent || '').replace(/\s+/g, ' ').trim();
      if (!text) return;

      const img = link.querySelector('img') as HTMLImageElement | null;
      items.push({
        id: `sidebar:${href}`,
        module: 'navigation',
        title: text,
        subtitle: href,
        icon: img?.getAttribute('src') || icons.nav,
        mode: '/',
        category: labels.nav,
        keywords: [text, href],
        action_type: 'navigate',
        url: href,
        priority: 65,
      });
    });

    const branchTrigger = document.querySelector('[data-bs-target="#switchBranchModal"]') as HTMLElement | null;
    if (branchTrigger) {
      items.push({
        id: 'local:switch_branch',
        module: 'base',
        title: backdrop!.dataset.actionBranch || "Changer d'agence",
        subtitle: labels.branchDesc,
        icon: icons.branch,
        mode: '>',
        category: labels.actions,
        keywords: ['agence', 'succursale', 'branch', 'switch'],
        action_type: 'callback',
        priority: 86,
        run: () => branchTrigger.click(),
      });
    }

    const sidebarToggle = document.getElementById('sidebarToggle') as HTMLButtonElement | null;
    if (sidebarToggle) {
      items.push({
        id: 'local:toggle_sidebar',
        module: 'base',
        title: labels.toggleSidebar,
        subtitle: labels.toggleSidebarDesc,
        icon: icons.nav,
        mode: '>',
        category: labels.actions,
        keywords: ['sidebar', 'menu', 'navigation', 'replier', 'toggle'],
        action_type: 'callback',
        priority: 60,
        run: () => sidebarToggle.click(),
      });
    }

    items.push(
      {
        id: 'local:profile',
        module: 'base',
        title: backdrop!.dataset.actionProfile || 'Mon Profil',
        subtitle: '/admin/base/profile',
        icon: icons.profile,
        mode: '/',
        category: labels.actions,
        keywords: ['profil', 'compte', 'account', 'user'],
        action_type: 'navigate',
        url: '/admin/base/profile',
        priority: 70,
      },
      {
        id: 'local:logout',
        module: 'base',
        title: backdrop!.dataset.actionLogout || 'Déconnexion',
        subtitle: '/admin/logout',
        icon: icons.logout,
        mode: '>',
        category: labels.actions,
        keywords: ['deconnexion', 'logout', 'quitter', 'signout'],
        action_type: 'navigate',
        url: '/admin/logout',
        priority: 40,
      }
    );

    return items;
  }

  function buildHelpItems(): SpotlightItem[] {
    const entries: Array<{ insert: string; title: string; subtitle: string; shortcut?: string }> = [
      {
        insert: 'query:',
        title: labels.helpQueryTitle,
        subtitle: labels.helpQueryDesc,
        shortcut: '/ · Alt+Q',
      },
      {
        insert: '> ',
        title: labels.helpCmdTitle,
        subtitle: labels.helpCmdDesc,
        shortcut: '> · Alt+C',
      },
      {
        insert: '/ ',
        title: labels.helpNavTitle,
        subtitle: labels.helpNavDesc,
        shortcut: 'Alt+G',
      },
      {
        insert: '',
        title: labels.helpAllTitle,
        subtitle: labels.helpAllDesc,
        shortcut: `${modSymbol}K`,
      },
    ];
    return entries.map((e, idx) => ({
      id: `help:mode:${idx}`,
      title: e.title,
      subtitle: e.subtitle,
      shortcut: e.shortcut,
      icon: icons.help,
      mode: '?',
      category: labels.help,
      action_type: 'callback',
      priority: 100 - idx,
      run: () => {
        input!.value = e.insert;
        input!.focus();
        onQueryChanged();
      },
    }));
  }

  function parseInput(raw: string): ParsedInput {
    if (subpageStack.length > 0) {
      return { mode: '', term: raw.trim(), queryTarget: '', queryHasSpace: false };
    }
    const trimmedStart = raw.trimStart();
    if (/^query:/i.test(trimmedStart)) {
      const rest = trimmedStart.slice(6);
      const spaceIdx = rest.search(/\s/);
      if (spaceIdx === -1) {
        return {
          mode: 'query:',
          term: '',
          queryTarget: rest.trim().toLowerCase(),
          queryHasSpace: false,
        };
      }
      return {
        mode: 'query:',
        term: rest.slice(spaceIdx + 1).trim(),
        queryTarget: rest.slice(0, spaceIdx).trim().toLowerCase(),
        queryHasSpace: true,
      };
    }
    if (trimmedStart.startsWith('>')) {
      return { mode: '>', term: trimmedStart.slice(1).trim(), queryTarget: '', queryHasSpace: false };
    }
    if (trimmedStart.startsWith('/')) {
      return { mode: '/', term: trimmedStart.slice(1).trim(), queryTarget: '', queryHasSpace: false };
    }
    if (trimmedStart.startsWith('?')) {
      return { mode: '?', term: trimmedStart.slice(1).trim(), queryTarget: '', queryHasSpace: false };
    }
    return { mode: '', term: raw.trim(), queryTarget: '', queryHasSpace: false };
  }

  function buildTargetSuggestions(targetDraft: string): SpotlightItem[] {
    const metas = getAllProviderMetas();
    const normDraft = normalizeText(targetDraft);
    const items: SpotlightItem[] = [];
    const seenTargets = new Set<string>();

    // Ajouter les cibles déclarées (ex: base.user, base.module)
    metas.forEach((meta) => {
      if (seenTargets.has(meta.target)) return;
      seenTargets.add(meta.target);
      const hay = normalizeText(`${meta.target} ${meta.label} ${meta.description || ''} ${meta.module}`);
      if (normDraft && !hay.includes(normDraft)) return;

      items.push({
        id: `query-target:${meta.target}`,
        module: meta.module,
        title: `query:${meta.target}`,
        subtitle: meta.description || meta.label,
        badge: meta.label,
        icon: meta.icon || icons.search,
        mode: 'query:',
        category: labels.targets,
        shortcut: 'Tab',
        action_type: 'callback',
        priority: meta.priority ?? 50,
        run: () => {
          input!.value = `query:${meta.target} `;
          input!.focus();
          onQueryChanged();
        },
      });
    });

    // Ajouter aussi le raccourci module complet (ex: query:base) si un module a 2+ filtres
    const countByModule = new Map<string, number>();
    metas.forEach((m) => countByModule.set(m.module, (countByModule.get(m.module) || 0) + 1));
    countByModule.forEach((count, modName) => {
      const modKey = modName.toLowerCase();
      if (count < 2 || seenTargets.has(modKey)) return;
      if (normDraft && !modKey.includes(normDraft)) return;
      items.push({
        id: `query-target:${modKey}`,
        module: modName,
        title: `query:${modKey}`,
        subtitle: `${labels.allModuleFilters} ${modName}`,
        badge: modName,
        icon: icons.search,
        mode: 'query:',
        category: labels.targets,
        shortcut: 'Tab',
        action_type: 'callback',
        priority: 40,
        run: () => {
          input!.value = `query:${modKey} `;
          input!.focus();
          onQueryChanged();
        },
      });
    });

    return items.sort((a, b) => (b.priority ?? 50) - (a.priority ?? 50));
  }

  function buildSeeAllItems(target: string, term: string): SpotlightItem[] {
    if (!target || !term) return [];
    const metas = getAllProviderMetas().filter((m) => {
      if (!m.see_all_url_template) return false;
      return target.includes('.') ? m.target === target : m.module.toLowerCase() === target;
    });

    return metas.map((m) => {
      const url = m.see_all_url_template!.replace('{query}', encodeURIComponent(term));
      const label = (m.see_all_label || `Voir tous les résultats (${m.label})`).replace('{query}', term);
      return {
        id: `see-all:${m.target}`,
        module: m.module,
        title: label,
        subtitle: url,
        badge: m.label,
        icon: icons.nav,
        category: m.label,
        action_type: 'navigate' as const,
        url,
        priority: 10,
      };
    });
  }

  function updateModeChips(activeMode: SpotlightMode): void {
    if (!modesBar) return;
    modesBar.style.display = subpageStack.length > 0 ? 'none' : '';
    modesBar.querySelectorAll<HTMLButtonElement>('.ds-cmdk-mode-chip').forEach((btn) => {
      const m = (btn.dataset.mode || '') as SpotlightMode;
      const isCurrent = m === activeMode;
      btn.classList.toggle('is-active', isCurrent);
      btn.setAttribute('aria-pressed', isCurrent ? 'true' : 'false');
    });
  }

  function renderBreadcrumb(): void {
    if (!breadcrumbEl) return;
    if (subpageStack.length === 0) {
      breadcrumbEl.innerHTML = '';
      breadcrumbEl.style.display = 'none';
      return;
    }
    breadcrumbEl.style.display = 'inline-flex';
    const current = subpageStack[subpageStack.length - 1];
    breadcrumbEl.innerHTML = '';
    const pill = document.createElement('button');
    pill.type = 'button';
    pill.className = 'ds-cmdk-crumb';
    pill.title = 'Retour (Backspace)';
    pill.textContent = `← ${current.title}`;
    pill.addEventListener('click', () => {
      subpageStack.pop();
      input!.value = '';
      input!.focus();
      onQueryChanged();
    });
    breadcrumbEl.appendChild(pill);
  }

  function setLoading(loading: boolean): void {
    if (spinnerEl) {
      spinnerEl.classList.toggle('is-visible', loading);
    }
  }

  function getMergedStaticItems(): SpotlightItem[] {
    const byId = new Map<string, SpotlightItem>();
    const seenUrls = new Set<string>();

    backendCommands.forEach((cmd) => {
      byId.set(cmd.id, cmd);
      if (cmd.url && cmd.action_type === 'navigate') {
        seenUrls.add(cmd.url);
      }
    });

    spaCommandsByScope.forEach((cmds) => {
      cmds.forEach((cmd) => byId.set(cmd.id, cmd));
    });

    collectSidebarAndLocalItems().forEach((item) => {
      if (item.url && item.action_type === 'navigate' && seenUrls.has(item.url)) {
        return;
      }
      if (!byId.has(item.id)) {
        byId.set(item.id, item);
      }
    });

    return Array.from(byId.values());
  }

  function computeVisibleItems(): SpotlightItem[] {
    const parsed = parseInput(input!.value);
    const normTerm = normalizeText(parsed.term);

    updateModeChips(parsed.mode);
    renderBreadcrumb();

    // Cas 1 : Sous-page empilée
    if (subpageStack.length > 0) {
      const top = subpageStack[subpageStack.length - 1];
      return (top.children || [])
        .map((c) => ({ item: c, score: scoreItem(c, normTerm) }))
        .filter((x) => x.score >= 0)
        .sort((a, b) => b.score - a.score)
        .map((x) => x.item);
    }

    // Cas 2 : Mode aide '?'
    if (parsed.mode === '?') {
      return buildHelpItems();
    }

    // Cas 3 : Mode recherche ciblée 'query:'
    if (parsed.mode === 'query:') {
      if (!parsed.queryHasSpace || !parsed.queryTarget) {
        return buildTargetSuggestions(parsed.queryTarget);
      }
      const seeAll = buildSeeAllItems(parsed.queryTarget, parsed.term);
      return [...dynamicItems, ...seeAll];
    }

    const staticPool = getMergedStaticItems();

    // Cas 4 : Champ vide en mode universel -> Récents + Top commandes/navigation
    if (!parsed.mode && !normTerm) {
      const recents = loadRecents();
      const recentItems: SpotlightItem[] = [];
      recents.forEach((r) => {
        const match = staticPool.find((s) => s.id === r.id);
        if (match) {
          recentItems.push({ ...match, category: labels.recents, icon: match.icon || icons.recent });
        } else if (r.url) {
          recentItems.push({
            id: r.id,
            title: r.title,
            subtitle: r.subtitle,
            badge: r.badge,
            icon: r.icon || icons.recent,
            category: labels.recents,
            action_type: 'navigate',
            url: r.url,
          });
        }
      });

      const recentIds = new Set(recentItems.map((r) => r.id));
      const suggested = staticPool
        .filter((item) => !recentIds.has(item.id))
        .sort((a, b) => (b.priority ?? 50) - (a.priority ?? 50))
        .slice(0, 12);

      return [...recentItems, ...suggested];
    }

    // Cas 5 : Filtrage local (Tout / '>' / '/') — 0 requête DB
    return staticPool
      .filter((item) => {
        if (!parsed.mode) return true;
        return item.mode === parsed.mode || (!item.mode && parsed.mode === '>');
      })
      .map((item) => ({ item, score: scoreItem(item, normTerm) }))
      .filter((x) => x.score >= 0)
      .sort((a, b) => b.score - a.score)
      .slice(0, 20)
      .map((x) => x.item);
  }

  function renderResults(): void {
    const parsed = parseInput(input!.value);
    const highlightTerm = parsed.mode === 'query:' && !parsed.queryHasSpace ? parsed.queryTarget : parsed.term;
    visibleItems = computeVisibleItems();
    resultsEl!.innerHTML = '';

    if (visibleItems.length === 0) {
      const empty = document.createElement('div');
      empty.className = 'ds-cmdk-empty';
      empty.textContent = labels.empty;
      resultsEl!.appendChild(empty);
      return;
    }

    if (activeIndex >= visibleItems.length) activeIndex = 0;

    const groups = new Map<string, SpotlightItem[]>();
    visibleItems.forEach((item) => {
      const groupName = item.category || (item.mode === '/' ? labels.nav : labels.actions);
      const list = groups.get(groupName) || [];
      list.push(item);
      groups.set(groupName, list);
    });

    const ordered: SpotlightItem[] = [];
    groups.forEach((groupItems, groupName) => {
      const heading = document.createElement('div');
      heading.className = 'ds-cmdk-group-title';
      heading.textContent = groupName;
      resultsEl!.appendChild(heading);

      groupItems.forEach((item) => {
        const idx = ordered.length;
        ordered.push(item);

        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = `ds-cmdk-item${idx === activeIndex ? ' is-active' : ''}`;
        btn.setAttribute('role', 'option');
        btn.setAttribute('aria-selected', idx === activeIndex ? 'true' : 'false');
        btn.dataset.index = String(idx);

        const main = document.createElement('span');
        main.className = 'ds-cmdk-item-main';

        const img = document.createElement('img');
        img.src = item.icon || icons.nav;
        img.alt = '';
        img.setAttribute('aria-hidden', 'true');
        img.className = 'ds-cmdk-item-icon';

        const textWrap = document.createElement('span');
        textWrap.className = 'ds-cmdk-item-texts';

        const title = document.createElement('span');
        title.className = 'ds-cmdk-item-title';
        title.innerHTML = highlightMatch(item.title, highlightTerm);
        textWrap.appendChild(title);

        if (item.subtitle) {
          const sub = document.createElement('span');
          sub.className = 'ds-cmdk-item-subtitle';
          sub.textContent = item.subtitle;
          textWrap.appendChild(sub);
        }

        main.appendChild(img);
        main.appendChild(textWrap);
        btn.appendChild(main);

        const meta = document.createElement('span');
        meta.className = 'ds-cmdk-item-meta';

        if (item.badge) {
          const badge = document.createElement('span');
          badge.className = 'ds-cmdk-item-badge';
          badge.textContent = item.badge;
          meta.appendChild(badge);
        }

        if (item.shortcut) {
          const kbd = document.createElement('kbd');
          kbd.className = 'ds-cmdk-item-kbd';
          kbd.textContent = item.shortcut;
          meta.appendChild(kbd);
        } else if (item.action_type === 'subpage') {
          const arrow = document.createElement('span');
          arrow.className = 'ds-cmdk-item-arrow';
          arrow.textContent = '›';
          meta.appendChild(arrow);
        }

        btn.appendChild(meta);

        btn.addEventListener('mouseenter', () => {
          activeIndex = idx;
          updateActiveClass();
        });
        btn.addEventListener('click', () => {
          void executeItem(item);
        });

        resultsEl!.appendChild(btn);
      });
    });

    visibleItems = ordered;
  }

  function updateActiveClass(): void {
    resultsEl!.querySelectorAll('.ds-cmdk-item').forEach((node) => {
      const el = node as HTMLElement;
      const isSelected = Number(el.dataset.index) === activeIndex;
      el.classList.toggle('is-active', isSelected);
      el.setAttribute('aria-selected', isSelected ? 'true' : 'false');
      if (isSelected) {
        el.scrollIntoView({ block: 'nearest' });
      }
    });
  }

  async function executeItem(item: SpotlightItem): Promise<void> {
    if (item.action_type === 'subpage') {
      subpageStack.push(item);
      input!.value = '';
      dynamicItems = [];
      activeIndex = 0;
      renderResults();
      input!.focus();
      return;
    }

    saveRecent(item);

    const stayOpen = item.id.startsWith('help:mode:') || item.id.startsWith('query-target:');
    if (!stayOpen) {
      closePalette();
    }

    if (item.action_type === 'callback' && typeof item.run === 'function') {
      await item.run();
      return;
    }

    if (item.action_type === 'js_event' && item.event_name) {
      window.dispatchEvent(new CustomEvent(item.event_name, { detail: item.event_detail || {} }));
      return;
    }

    if (item.action_type === 'api_post' && item.url) {
      if (item.confirm_message && !window.confirm(item.confirm_message)) {
        return;
      }
      const melodi = getMelodi();
      try {
        const res = melodi.api
          ? await melodi.api.post<{ success?: boolean; message?: string; error?: string }>(item.url, {})
          : ((await (await fetch(item.url, { method: 'POST' })).json()) as { success?: boolean; message?: string; error?: string });
        if (res?.success === false) {
          melodi.toast?.(res.error || labels.toastError, 'danger');
        } else {
          melodi.toast?.(res?.message || `${item.title} — ${labels.toastDone}`, 'success');
        }
      } catch {
        melodi.toast?.(labels.toastNetwork, 'danger');
      }
      return;
    }

    if (item.url) {
      window.location.href = item.url;
    }
  }

  async function fetchTargetedResults(target: string, term: string): Promise<void> {
    if (!target) {
      dynamicItems = [];
      setLoading(false);
      return;
    }

    if (activeAbort) activeAbort.abort();
    const controller = new AbortController();
    activeAbort = controller;
    setLoading(true);

    try {
      const tasks: Array<Promise<SpotlightItem[]>> = [];

      // Backend ciblé (uniquement le module / filtre demandé)
      const params = new URLSearchParams({
        target,
        q: term,
        path: window.location.pathname,
      });
      tasks.push(
        fetch(`/api/base/spotlight/query?${params.toString()}`, { signal: controller.signal })
          .then((r) => (r.ok ? r.json() : { items: [] }))
          .then((d: QueryResponse) => (Array.isArray(d.items) ? d.items : []))
          .catch(() => [])
      );

      // Frontend providers ciblés correspondants
      const hasFilter = target.includes('.');
      frontendProviders.forEach((prov) => {
        const key = providerTargetKey(prov);
        const matches = hasFilter ? key === target : prov.module.trim().toLowerCase() === target;
        if (!matches) return;
        tasks.push(
          Promise.resolve(prov.search(term, { path: window.location.pathname, target }))
            .then((list) =>
              (list || []).map((item) => ({
                ...item,
                category: item.category || prov.label,
              }))
            )
            .catch(() => [])
        );
      });

      const batches = await Promise.all(tasks);
      if (controller.signal.aborted) return;

      dynamicItems = batches.flat();
      renderResults();
    } finally {
      if (activeAbort === controller) {
        setLoading(false);
      }
    }
  }

  function onQueryChanged(): void {
    activeIndex = 0;
    const parsed = parseInput(input!.value);

    if (parsed.mode !== 'query:' || !parsed.queryHasSpace) {
      dynamicItems = [];
      if (activeAbort) activeAbort.abort();
      setLoading(false);
      renderResults();
      return;
    }

    renderResults();
    if (debounceTimer !== null) window.clearTimeout(debounceTimer);
    debounceTimer = window.setTimeout(() => {
      void fetchTargetedResults(parsed.queryTarget, parsed.term);
    }, 220);
  }

  function openPalette(initialQuery = ''): void {
    if (!backdrop!.classList.contains('is-open')) {
      lastFocused = document.activeElement as HTMLElement | null;
    }
    subpageStack = [];
    dynamicItems = [];
    activeIndex = 0;
    input!.value = initialQuery;
    input!.setAttribute('placeholder', labels.placeholder);
    backdrop!.classList.add('is-open');
    backdrop!.setAttribute('aria-hidden', 'false');
    renderResults();
    window.setTimeout(() => {
      input!.focus();
      input!.setSelectionRange(input!.value.length, input!.value.length);
    }, 20);

    void ensureBackendCatalog().then(() => {
      if (backdrop!.classList.contains('is-open')) {
        renderResults();
        const parsed = parseInput(input!.value);
        if (parsed.mode === 'query:' && parsed.queryHasSpace && parsed.queryTarget) {
          void fetchTargetedResults(parsed.queryTarget, parsed.term);
        }
      }
    });
  }

  function closePalette(): void {
    if (!backdrop!.classList.contains('is-open')) return;
    if (activeAbort) activeAbort.abort();
    if (debounceTimer !== null) window.clearTimeout(debounceTimer);
    setLoading(false);
    subpageStack = [];
    backdrop!.classList.remove('is-open');
    backdrop!.setAttribute('aria-hidden', 'true');
    if (lastFocused && typeof lastFocused.focus === 'function') {
      lastFocused.focus();
    }
  }

  // Événements UI
  trigger?.addEventListener('click', () => openPalette(''));
  closeBtn?.addEventListener('click', closePalette);
  backdrop.addEventListener('click', (e) => {
    if (e.target === backdrop) closePalette();
  });

  modesBar?.addEventListener('click', (e) => {
    const target = (e.target as HTMLElement | null)?.closest('.ds-cmdk-mode-chip') as HTMLButtonElement | null;
    if (!target) return;
    const mode = (target.dataset.mode || '') as SpotlightMode;
    const parsed = parseInput(input.value);
    if (mode === 'query:') {
      input.value = 'query:';
    } else if (mode) {
      input.value = `${mode} ${parsed.term}`.trimEnd() + (parsed.term ? '' : ' ');
    } else {
      input.value = parsed.term;
    }
    input.focus();
    onQueryChanged();
  });

  input.addEventListener('input', onQueryChanged);

  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (visibleItems.length > 0) {
        activeIndex = (activeIndex + 1) % visibleItems.length;
        updateActiveClass();
      }
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (visibleItems.length > 0) {
        activeIndex = (activeIndex - 1 + visibleItems.length) % visibleItems.length;
        updateActiveClass();
      }
    } else if (e.key === 'Tab') {
      const chosen = visibleItems[activeIndex];
      if (chosen && chosen.id.startsWith('query-target:')) {
        e.preventDefault();
        void executeItem(chosen);
      }
    } else if (e.key === 'Enter') {
      e.preventDefault();
      const chosen = visibleItems[activeIndex];
      if (chosen) {
        void executeItem(chosen);
      }
    } else if (e.key === 'Backspace' && input.value === '' && subpageStack.length > 0) {
      e.preventDefault();
      subpageStack.pop();
      activeIndex = 0;
      renderResults();
    } else if (e.key === 'Escape') {
      e.preventDefault();
      if (subpageStack.length > 0) {
        subpageStack.pop();
        input.value = '';
        renderResults();
      } else {
        closePalette();
      }
    }
  });

  // Raccourcis globaux style GitHub (Option 1 — 0 conflit navigateur)
  document.addEventListener('keydown', (e) => {
    const mod = e.metaKey || e.ctrlKey;
    const key = e.key.toLowerCase();
    const isOpen = backdrop.classList.contains('is-open');

    // 1. Ctrl+K / Cmd+K : ouvrir ou fermer le Spotlight
    if (mod && !e.shiftKey && !e.altKey && key === 'k') {
      e.preventDefault();
      if (isOpen) {
        closePalette();
      } else {
        openPalette('');
      }
      return;
    }

    // 2. Ctrl+Shift+P / Cmd+Shift+P : ouvrir directement en mode Commandes '>'
    if (mod && e.shiftKey && !e.altKey && key === 'p') {
      e.preventDefault();
      openPalette('> ');
      return;
    }

    // 3. Raccourcis Alt (fonctionnent partout, même dans un champ texte)
    if (e.altKey && !mod) {
      if (key === 'q') {
        e.preventDefault();
        openPalette('query:');
        return;
      }
      if (key === 'c') {
        e.preventDefault();
        openPalette('> ');
        return;
      }
      if (key === 'g') {
        e.preventDefault();
        openPalette('/ ');
        return;
      }
      if (isOpen) {
        if (e.key === '1') { e.preventDefault(); input.value = ''; onQueryChanged(); return; }
        if (e.key === '2') { e.preventDefault(); input.value = 'query:'; onQueryChanged(); return; }
        if (e.key === '3') { e.preventDefault(); input.value = '> '; onQueryChanged(); return; }
        if (e.key === '4') { e.preventDefault(); input.value = '/ '; onQueryChanged(); return; }
      }
    }

    // 4. Touches directes style GitHub (hors champ texte et Spotlight fermé)
    if (!isOpen && !mod && !e.altKey && !isEditableElement(e.target)) {
      if (e.key === '/') {
        e.preventDefault();
        openPalette('query:');
        return;
      }
      if (e.key === '>') {
        e.preventDefault();
        openPalette('> ');
        return;
      }
      if (e.key === '?') {
        e.preventDefault();
        openPalette('?');
        return;
      }
    }

    if (e.key === 'Escape' && isOpen) {
      closePalette();
    }
  });

  // Exposition de l'API publique frontend pour les SPAs MelodiJS
  const publicApi: SpotlightPublicAPI = {
    open: (initialQuery?: string) => openPalette(initialQuery || ''),
    close: () => closePalette(),
    registerCommands: (scopeId: string, commands: SpotlightItem[]) => {
      spaCommandsByScope.set(scopeId, commands);
      if (backdrop.classList.contains('is-open')) renderResults();
      return () => {
        spaCommandsByScope.delete(scopeId);
      };
    },
    registerProvider: (provider: SpotlightFrontendProvider) => {
      frontendProviders.set(provider.id, provider);
      return () => {
        frontendProviders.delete(provider.id);
      };
    },
    unregister: (scopeId: string) => {
      spaCommandsByScope.delete(scopeId);
      frontendProviders.forEach((prov, key) => {
        if (prov.scopeId === scopeId || key === scopeId) {
          frontendProviders.delete(key);
        }
      });
    },
    invalidateCatalog: () => {
      backendCatalogLoaded = false;
    },
  };

  getMelodi().spotlight = publicApi;
}
