// @ts-nocheck
import { createApp } from '/static/base/melodiJS/index.js';
import { router } from './router.js';
import { store } from './store.js';

const DEV_ROUTES = ['deployment', 'services', 'server', 'cache', 'tasks', 'auth-extensions'];

function iconUrl(name, fill = '#475569') {
  if (typeof window._url === 'function') {
    const u = window._url('icons', { name, fill });
    if (u) return u;
  }
  return `/static_base_icons?name=${encodeURIComponent(name)}&fill=${encodeURIComponent(fill)}`;
}

function getI18n(key, fallback) {
  const dict = window.__MELODI_SETTINGS_I18N__ || {};
  return typeof dict[key] === 'string' && dict[key].length > 0 ? dict[key] : fallback;
}

function startSettingsApp() {
  const mountEl = document.getElementById('settings-app');
  if (!mountEl) return;

  const initialHash = window.location.hash.replace(/^#\/?/, '') || 'general';

  const app = createApp({
    delimiters: ['[[', ']]'],
    data() {
      return {
        currentHash: initialHash,
        devMenuOpen: DEV_ROUTES.includes(initialHash),
      };
    },
    computed: {
      hostingPolicy() {
        return this.$store.state.hostingPolicy || { enabled: false, ui_mode: 'readonly', provider: {}, locks: {}, enforce: {} };
      },
      isHostingEnabled() {
        return !!this.hostingPolicy.enabled;
      },
      isHostingHiddenMode() {
        return this.isHostingEnabled && this.hostingPolicy.ui_mode === 'hidden';
      },
      isDeveloperRoute() {
        return DEV_ROUTES.includes(this.currentHash);
      },
    },
    methods: {
      tr(key, fallback) {
        return getI18n(key, fallback);
      },
      navTo(route) {
        this.currentHash = route;
        if (DEV_ROUTES.includes(route)) {
          this.devMenuOpen = true;
        }
        window.location.hash = `#/${route}`;
      },
      toggleDevMenu() {
        this.devMenuOpen = !this.devMenuOpen;
      },
      icon(name, fill = '#475569') {
        return iconUrl(name, fill);
      },
      isLocked(lockKey) {
        return !!(this.isHostingEnabled && this.hostingPolicy.locks && this.hostingPolicy.locks[lockKey]);
      },
      isHidden(lockKey) {
        return this.isHostingHiddenMode && this.isLocked(lockKey);
      },
    },
    mounted() {
      const updateHash = () => {
        const h = window.location.hash.replace(/^#\/?/, '') || 'general';
        this.currentHash = h;
        if (DEV_ROUTES.includes(h)) {
          this.devMenuOpen = true;
        }
      };
      window.addEventListener('hashchange', updateHash);
      updateHash();
      this.$store.dispatch('fetchAll');
    },
    template: `
      <div class="settings-spa-root">
        <!-- En-tête Général -->
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4">
          <div>
            <h2 class="h4 fw-bold mb-1" style="color: var(--ds-color-text, #0f172a);">
              [[ tr('page_title', 'Paramètres du Système') ]]
            </h2>
            <p class="text-muted small mb-0">
              [[ tr('page_subtitle', "Configurez l'identité de votre organisation, le stockage et vos sites web. Les options techniques sont regroupées dans le sous-menu Développeur.") ]]
            </p>
          </div>
          <div class="d-flex align-items-center gap-2">
            <span v-if="isHostingEnabled" class="ds-badge ds-badge-warning d-inline-flex align-items-center gap-1" data-testid="hosting-mode-badge">
              <img :src="icon('lock', '#b45309')" style="width: 14px; height: 14px;" alt="" />
              Géré par [[ hostingPolicy.provider && hostingPolicy.provider.name ? hostingPolicy.provider.name : 'votre hébergeur' ]]
            </span>
            <span v-else class="ds-badge ds-badge-info d-inline-flex align-items-center gap-1">
              <img :src="icon('verified', '#0284c7')" style="width: 14px; height: 14px;" alt="" />
              Production Ready
            </span>
          </div>
        </div>

        <!-- Bandeau Mode Hébergeur -->
        <div v-if="isHostingEnabled" class="ds-alert ds-alert-info mb-3 d-flex flex-column flex-md-row justify-content-between align-items-start align-items-md-center gap-2" data-testid="hosting-mode-banner">
          <div class="d-flex align-items-start gap-2">
            <img :src="icon('shield', '#0284c7')" style="width: 18px; height: 18px; margin-top: 2px;" alt="" />
            <div class="small">
              <strong>Mode Hébergeur actif ([[ hostingPolicy.provider && hostingPolicy.provider.name ? hostingPolicy.provider.name : 'Votre hébergeur' ]])</strong> —
              [[ hostingPolicy.provider && hostingPolicy.provider.message ? hostingPolicy.provider.message : "La mise à l'échelle et l'infrastructure sont gérées par votre hébergeur." ]]
            </div>
          </div>
          <a
            v-if="hostingPolicy.provider && hostingPolicy.provider.support_url"
            :href="hostingPolicy.provider.support_url"
            target="_blank"
            rel="noopener noreferrer"
            class="ds-btn ds-btn-secondary ds-btn-sm text-nowrap"
          >
            Support hébergeur ↗
          </a>
        </div>

        <!-- Alertes Globales -->
        <div v-if="$store.state.successMessage" class="ds-alert ds-alert-success mb-3 d-flex justify-content-between align-items-center">
          <div class="d-flex align-items-center gap-2">
            <img :src="icon('check_circle', '#16a34a')" style="width: 18px; height: 18px;" alt="" />
            <span>[[ $store.state.successMessage ]]</span>
          </div>
          <button type="button" class="btn-close" aria-label="Fermer" @click="$store.commit('SET_SUCCESS_MESSAGE', null)"></button>
        </div>
        <div v-if="$store.state.error" class="ds-alert ds-alert-danger mb-3 d-flex justify-content-between align-items-center">
          <div class="d-flex align-items-center gap-2">
            <img :src="icon('error', '#dc2626')" style="width: 18px; height: 18px;" alt="" />
            <span>[[ $store.state.error ]]</span>
          </div>
          <button type="button" class="btn-close" aria-label="Fermer" @click="$store.commit('SET_ERROR', null)"></button>
        </div>

        <div class="row g-4">
          <!-- Sidebar Navigation Simplifiée (Desktop) / Barre Horizontale (Mobile) -->
          <div class="col-xl-3 col-lg-4">
            <div class="ds-card p-2 p-lg-3 shadow-sm settings-nav-card">
              <div class="settings-nav-primary">
                <!-- Catégorie 1: Paramètres généraux (toujours visible) -->
                <div class="settings-nav-group-label text-uppercase fw-bold text-muted small px-2 mb-2" style="font-size: 0.72rem; letter-spacing: 0.05em;">
                  [[ tr('general_nav_group', 'Paramètres généraux') ]]
                </div>
                <div class="settings-nav-group d-flex flex-column gap-1 mb-lg-3">
                  <a href="#/general" class="ds-sidebar-item" :class="{ active: currentHash === 'general' }" @click="navTo('general')">
                    <img :src="icon('tune', '#475569')" class="nav-icon" alt="" />
                    <span>[[ tr('nav_overview', "Vue d'ensemble") ]]</span>
                  </a>
                  <a v-if="!isHidden('storage')" href="#/storage" class="ds-sidebar-item" :class="{ active: currentHash === 'storage' }" @click="navTo('storage')">
                    <img :src="icon('folder_open', '#475569')" class="nav-icon" alt="" />
                    <span>[[ tr('nav_storage', 'Stockage & Fichiers') ]]</span>
                    <img v-if="isLocked('storage')" :src="icon('lock', '#94a3b8')" class="ms-auto" style="width: 14px; height: 14px;" title="Verrouillé par votre hébergeur" alt="" />
                  </a>
                  <a href="#/websites" class="ds-sidebar-item" :class="{ active: currentHash === 'websites' || currentHash === 'web-sites' }" @click="navTo('websites')">
                    <img :src="icon('language', '#475569')" class="nav-icon" alt="" />
                    <span>[[ tr('nav_websites', 'Sites Web') ]]</span>
                  </a>
                </div>

                <!-- Bouton Sous-menu Développeur (replié par défaut) -->
                <div class="settings-dev-divider d-none d-lg-block border-top my-2"></div>
                <button
                  type="button"
                  class="ds-sidebar-item settings-dev-toggle w-100 border-0 bg-transparent text-start"
                  :class="{ 'is-open': devMenuOpen, active: isDeveloperRoute && !devMenuOpen }"
                  :aria-expanded="devMenuOpen ? 'true' : 'false'"
                  aria-controls="settings-dev-submenu"
                  data-testid="settings-dev-toggle"
                  @click="toggleDevMenu"
                >
                  <img :src="icon('code', '#475569')" class="nav-icon" alt="" />
                  <span>[[ tr('dev_section_title', 'Développeur') ]]</span>
                  <span class="ds-badge ds-badge-warning ms-auto settings-dev-badge">[[ tr('dev_badge', 'Avancé') ]]</span>
                  <img :src="icon('expand_more', '#64748b')" class="settings-dev-chevron" :class="{ 'is-open': devMenuOpen }" alt="" aria-hidden="true" />
                </button>
              </div>

              <!-- Sous-menu Développeur (masqué par défaut) -->
              <div v-if="devMenuOpen" id="settings-dev-submenu" class="settings-dev-list mt-2" data-testid="settings-dev-submenu">
                <a v-if="!isHidden('deployment_profile')" href="#/deployment" class="ds-sidebar-item" :class="{ active: currentHash === 'deployment' }" @click="navTo('deployment')">
                  <img :src="icon('cloud_done', '#475569')" class="nav-icon" alt="" />
                  <span>[[ tr('nav_deployment', 'Déploiement & Scalabilité') ]]</span>
                  <img v-if="isLocked('deployment_profile')" :src="icon('lock', '#94a3b8')" class="ms-auto" style="width: 14px; height: 14px;" title="Verrouillé par votre hébergeur" alt="" />
                </a>
                <a v-if="!isHidden('workers')" href="#/services" class="ds-sidebar-item" :class="{ active: ['services', 'server'].includes(currentHash) }" @click="navTo('services')">
                  <img :src="icon('dns', '#475569')" class="nav-icon" alt="" />
                  <span>[[ tr('nav_workers', 'Serveur ASGI & Workers') ]]</span>
                  <img v-if="isLocked('workers')" :src="icon('lock', '#94a3b8')" class="ms-auto" style="width: 14px; height: 14px;" title="Verrouillé par votre hébergeur" alt="" />
                </a>
                <a v-if="!isHidden('cache')" href="#/cache" class="ds-sidebar-item" :class="{ active: currentHash === 'cache' }" @click="navTo('cache')">
                  <img :src="icon('speed', '#475569')" class="nav-icon" alt="" />
                  <span>[[ tr('nav_cache', 'Performance & Cache') ]]</span>
                  <img v-if="isLocked('cache')" :src="icon('lock', '#94a3b8')" class="ms-auto" style="width: 14px; height: 14px;" title="Verrouillé par votre hébergeur" alt="" />
                </a>
                <a v-if="!isHidden('tasks')" href="#/tasks" class="ds-sidebar-item" :class="{ active: currentHash === 'tasks' }" @click="navTo('tasks')">
                  <img :src="icon('schedule', '#475569')" class="nav-icon" alt="" />
                  <span>[[ tr('nav_tasks', 'Tâches Asynchrones') ]]</span>
                  <img v-if="isLocked('tasks')" :src="icon('lock', '#94a3b8')" class="ms-auto" style="width: 14px; height: 14px;" title="Verrouillé par votre hébergeur" alt="" />
                </a>
                <a href="#/auth-extensions" class="ds-sidebar-item" :class="{ active: currentHash === 'auth-extensions' }" @click="navTo('auth-extensions')">
                  <img :src="icon('security', '#475569')" class="nav-icon" alt="" />
                  <span>[[ tr('nav_auth', 'Extensions & Auth') ]]</span>
                </a>
                <a href="/admin/base/settings/hub" class="ds-sidebar-item">
                  <img :src="icon('hub', '#475569')" class="nav-icon" alt="" />
                  <span>[[ tr('nav_hub', 'MELODI Hub & Télémétrie') ]]</span>
                </a>
              </div>
            </div>
          </div>

          <!-- Zone de contenu principale (Routeur) -->
          <div class="col-xl-9 col-lg-8">
            <!-- Bandeau d'avertissement sur les sections Développeur -->
            <div v-if="isDeveloperRoute" class="ds-alert ds-alert-warning mb-3 d-flex flex-column flex-md-row justify-content-between align-items-start align-items-md-center gap-2" role="note" data-testid="settings-dev-warning">
              <div class="d-flex align-items-start gap-2">
                <img :src="icon('warning', '#b45309')" style="width: 18px; height: 18px; margin-top: 2px;" alt="" aria-hidden="true" />
                <div class="small">
                  <strong>[[ tr('dev_warning_title', 'Paramètres Développeur') ]]</strong> —
                  [[ tr('dev_warning_desc', "Ces options avancées concernent l'infrastructure, les performances et la sécurité technique. Modifiez-les avec précaution.") ]]
                </div>
              </div>
              <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm text-nowrap" @click="navTo('general')">
                [[ tr('dev_back_general', 'Retour aux paramètres généraux') ]]
              </button>
            </div>

            <router-view></router-view>
          </div>
        </div>
      </div>
    `,
  });

  app.use(router);
  app.use(store);
  app.mount(mountEl);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', startSettingsApp);
} else {
  setTimeout(startSettingsApp, 0);
}
