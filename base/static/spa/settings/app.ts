// @ts-nocheck
import { createApp } from '/static/base/melodiJS/index.js';
import { router } from './router.js';
import { store } from './store.js';

function startSettingsApp() {
  const mountEl = document.getElementById('settings-app');
  if (!mountEl) return;

  const app = createApp({
    delimiters: ['[[', ']]'],
    data() {
      return {
        currentHash: window.location.hash.replace(/^#\/?/, '') || 'general',
      };
    },
    methods: {
      navTo(route) {
        this.currentHash = route;
        window.location.hash = `#/${route}`;
      },
    },
    mounted() {
      const updateHash = () => {
        const h = window.location.hash.replace(/^#\/?/, '') || 'general';
        this.currentHash = h;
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
              Paramètres du Système
            </h2>
            <p class="text-muted small mb-0">
              Pilotez l'organisation, les sites web, la sécurité, l'infrastructure, la fiscalité et les services de MELODI ERP.
            </p>
          </div>
          <div class="d-flex align-items-center gap-2">
            <span class="ds-badge ds-badge-info d-inline-flex align-items-center gap-1">
              <img src="/static_base_icons?name=verified&fill=%230284c7" style="width: 14px; height: 14px;" />
              Production Ready
            </span>
          </div>
        </div>

        <!-- Alertes Globales -->
        <div v-if="$store.state.successMessage" class="ds-alert ds-alert-success mb-3 d-flex justify-content-between align-items-center">
          <div class="d-flex align-items-center gap-2">
            <img src="/static_base_icons?name=check_circle&fill=%2316a34a" style="width: 18px; height: 18px;" />
            <span>[[ $store.state.successMessage ]]</span>
          </div>
          <button type="button" class="btn-close" @click="$store.commit('SET_SUCCESS_MESSAGE', null)"></button>
        </div>
        <div v-if="$store.state.error" class="ds-alert ds-alert-danger mb-3 d-flex justify-content-between align-items-center">
          <div class="d-flex align-items-center gap-2">
            <img src="/static_base_icons?name=error&fill=%23dc2626" style="width: 18px; height: 18px;" />
            <span>[[ $store.state.error ]]</span>
          </div>
          <button type="button" class="btn-close" @click="$store.commit('SET_ERROR', null)"></button>
        </div>

        <div class="row g-4">
          <!-- Sidebar Navigation Catégorisée -->
          <div class="col-xl-3 col-lg-4">
            <div class="ds-card p-3 shadow-sm sticky-top" style="top: 80px;">

              <!-- Catégorie 1: Général & Identité -->
              <div class="text-uppercase fw-bold text-muted small px-2 mb-2" style="font-size: 0.72rem; letter-spacing: 0.05em;">
                Général & Territoires
              </div>
              <div class="d-flex flex-column gap-1 mb-3">
                <a href="#/general" class="ds-sidebar-item" :class="{ active: currentHash === 'general' }" @click="navTo('general')">
                  <img src="/static_base_icons?name=tune&fill=%23475569" class="nav-icon" />
                  <span>Vue d'ensemble</span>
                </a>
                <a href="#/organization" class="ds-sidebar-item" :class="{ active: currentHash === 'organization' }" @click="navTo('organization')">
                  <img src="/static_base_icons?name=business&fill=%23475569" class="nav-icon" />
                  <span>Organisation & Siège</span>
                </a>
                <a href="#/geo" class="ds-sidebar-item" :class="{ active: currentHash === 'geo' }" @click="navTo('geo')">
                  <img src="/static_base_icons?name=public&fill=%23475569" class="nav-icon" />
                  <span>Référentiel Géographique</span>
                </a>
                <a href="#/websites" class="ds-sidebar-item" :class="{ active: currentHash === 'websites' }" @click="navTo('websites')">
                  <img src="/static_base_icons?name=web&fill=%23475569" class="nav-icon" />
                  <span>Gestion des Sites Web</span>
                  <span class="ms-auto ds-badge ds-badge-sm ds-badge-secondary" v-if="$store.state.websites.length">[[ $store.state.websites.length ]]</span>
                </a>
              </div>

              <!-- Catégorie 2: Accès & Sécurité -->
              <div class="text-uppercase fw-bold text-muted small px-2 mb-2" style="font-size: 0.72rem; letter-spacing: 0.05em;">
                Accès & Sécurité
              </div>
              <div class="d-flex flex-column gap-1 mb-3">
                <a href="#/auth-extensions" class="ds-sidebar-item" :class="{ active: currentHash === 'auth-extensions' }" @click="navTo('auth-extensions')">
                  <img src="/static_base_icons?name=security&fill=%23475569" class="nav-icon" />
                  <span>Extensions & Auth</span>
                </a>
              </div>

              <!-- Catégorie 3: Système & Services -->
              <div class="text-uppercase fw-bold text-muted small px-2 mb-2" style="font-size: 0.72rem; letter-spacing: 0.05em;">
                Système & Scalabilité
              </div>
              <div class="d-flex flex-column gap-1 mb-3">
                <a href="#/services" class="ds-sidebar-item" :class="{ active: currentHash === 'services' }" @click="navTo('services')">
                  <img src="/static_base_icons?name=hub&fill=%23475569" class="nav-icon" />
                  <span>Vue Services Globale</span>
                </a>
                <a href="#/websocket" class="ds-sidebar-item" :class="{ active: currentHash === 'websocket' }" @click="navTo('websocket')">
                  <img src="/static_base_icons?name=sync_alt&fill=%23475569" class="nav-icon" />
                  <span>WebSocket & Cluster</span>
                </a>
                <a href="#/server" class="ds-sidebar-item" :class="{ active: currentHash === 'server' }" @click="navTo('server')">
                  <img src="/static_base_icons?name=dns&fill=%23475569" class="nav-icon" />
                  <span>ASGI & Workers CPU</span>
                </a>
                <a href="#/process-manager" class="ds-sidebar-item" :class="{ active: currentHash === 'process-manager' }" @click="navTo('process-manager')">
                  <img src="/static_base_icons?name=terminal&fill=%23475569" class="nav-icon" />
                  <span>Superviseur Process</span>
                </a>
              </div>

              <!-- Catégorie 4: Données & Performance -->
              <div class="text-uppercase fw-bold text-muted small px-2 mb-2" style="font-size: 0.72rem; letter-spacing: 0.05em;">
                Données & Performance
              </div>
              <div class="d-flex flex-column gap-1 mb-3">
                <a href="#/storage" class="ds-sidebar-item" :class="{ active: currentHash === 'storage' }" @click="navTo('storage')">
                  <img src="/static_base_icons?name=inventory_2&fill=%23475569" class="nav-icon" />
                  <span>Stockage Fichiers</span>
                </a>
                <a href="#/cache" class="ds-sidebar-item" :class="{ active: currentHash === 'cache' }" @click="navTo('cache')">
                  <img src="/static_base_icons?name=speed&fill=%23475569" class="nav-icon" />
                  <span>Performance & Cache</span>
                </a>
                <a href="#/tasks" class="ds-sidebar-item" :class="{ active: currentHash === 'tasks' }" @click="navTo('tasks')">
                  <img src="/static_base_icons?name=schedule&fill=%23475569" class="nav-icon" />
                  <span>Tâches Asynchrones</span>
                </a>
              </div>

              <!-- Catégorie 5: Communications & Finances -->
              <div class="text-uppercase fw-bold text-muted small px-2 mb-2" style="font-size: 0.72rem; letter-spacing: 0.05em;">
                Communications & Finances
              </div>
              <div class="d-flex flex-column gap-1 mb-3">
                <a href="#/email" class="ds-sidebar-item" :class="{ active: currentHash === 'email' }" @click="navTo('email')">
                  <img src="/static_base_icons?name=mail&fill=%23475569" class="nav-icon" />
                  <span>Serveurs SMTP & Email</span>
                </a>
                <a href="#/currencies" class="ds-sidebar-item" :class="{ active: currentHash === 'currencies' }" @click="navTo('currencies')">
                  <img src="/static_base_icons?name=payments&fill=%23475569" class="nav-icon" />
                  <span>Devises & Taux</span>
                </a>
                <a href="#/taxes" class="ds-sidebar-item" :class="{ active: currentHash === 'taxes' }" @click="navTo('taxes')">
                  <img src="/static_base_icons?name=receipt_long&fill=%23475569" class="nav-icon" />
                  <span>Taxes & Fiscalité</span>
                </a>
              </div>

              <!-- Catégorie 6: Écosystème & Hub -->
              <div class="text-uppercase fw-bold text-muted small px-2 mb-2" style="font-size: 0.72rem; letter-spacing: 0.05em;">
                Écosystème & Hub
              </div>
              <div class="d-flex flex-column gap-1">
                <a href="#/hub" class="ds-sidebar-item" :class="{ active: currentHash === 'hub' }" @click="navTo('hub')">
                  <img src="/static_base_icons?name=key&fill=%23475569" class="nav-icon" />
                  <span>Melodi Hub & Licence</span>
                </a>
              </div>

            </div>
          </div>

          <!-- Zone de contenu principale (Routeur) -->
          <div class="col-xl-9 col-lg-8">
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
