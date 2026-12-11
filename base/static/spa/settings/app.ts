// @ts-nocheck
import { createApp } from '/static/base/melodiJS/index.js';
import { router } from './router.js';
import { store } from './store.js';

function iconUrl(name, fill = '#475569') {
  if (typeof window._url === 'function') {
    const u = window._url('icons', { name, fill });
    if (u) return u;
  }
  return `/static_base_icons?name=${encodeURIComponent(name)}&fill=${encodeURIComponent(fill)}`;
}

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
    },
    methods: {
      navTo(route) {
        this.currentHash = route;
        window.location.hash = `#/${route}`;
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
              Pilotez l'organisation, la sécurité, l'infrastructure, le stockage et les services de MELODI ERP.
            </p>
          </div>
          <div class="d-flex align-items-center gap-2">
            <span v-if="isHostingEnabled" class="ds-badge ds-badge-warning d-inline-flex align-items-center gap-1" data-testid="hosting-mode-badge">
              <img :src="icon('lock', '#b45309')" style="width: 14px; height: 14px;" alt="" />
              Géré par [[ hostingPolicy.provider && hostingPolicy.provider.name ? hostingPolicy.provider.name : 'votre hébergeur' ]]
            </span>
            <span v-else class="ds-badge ds-badge-info d-inline-flex align-items-center gap-1">
              <img :src="icon('verified', '#0284c7')" style="width: 14px; height: 14px;" />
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
            <img :src="icon('check_circle', '#16a34a')" style="width: 18px; height: 18px;" />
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
          <!-- Sidebar Navigation Catégorisée (Desktop) / Barre Horizontale (Mobile) -->
          <div class="col-xl-3 col-lg-4">
            <div class="ds-card p-2 p-lg-3 shadow-sm settings-nav-card">

              <!-- Catégorie 1: Général & Instance -->
              <div class="settings-nav-group-label text-uppercase fw-bold text-muted small px-2 mb-2" style="font-size: 0.72rem; letter-spacing: 0.05em;">
                Général & Instance
              </div>
              <div class="settings-nav-group d-flex flex-column gap-1 mb-lg-3">
                <a href="#/general" class="ds-sidebar-item" :class="{ active: currentHash === 'general' }" @click="navTo('general')">
                  <img :src="icon('tune', '#475569')" class="nav-icon" alt="" />
                  <span>Vue d'ensemble</span>
                </a>
                <a href="#/websites" class="ds-sidebar-item" :class="{ active: currentHash === 'websites' }" @click="navTo('websites')">
                  <img :src="icon('language', '#475569')" class="nav-icon" alt="" />
                  <span>Sites Web</span>
                </a>
              </div>

              <!-- Catégorie 2: Sécurité & Authentification -->
              <div class="settings-nav-group-label text-uppercase fw-bold text-muted small px-2 mb-2" style="font-size: 0.72rem; letter-spacing: 0.05em;">
                Sécurité & Authentification
              </div>
              <div class="settings-nav-group d-flex flex-column gap-1 mb-lg-3">
                <a href="#/auth-extensions" class="ds-sidebar-item" :class="{ active: currentHash === 'auth-extensions' }" @click="navTo('auth-extensions')">
                  <img :src="icon('security', '#475569')" class="nav-icon" alt="" />
                  <span>Extensions & Auth</span>
                </a>
              </div>

              <!-- Catégorie 3: Système & Performance -->
              <div class="settings-nav-group-label text-uppercase fw-bold text-muted small px-2 mb-2" style="font-size: 0.72rem; letter-spacing: 0.05em;">
                Système & Performance
              </div>
              <div class="settings-nav-group d-flex flex-column gap-1">
                <a v-if="!isHidden('deployment_profile')" href="#/deployment" class="ds-sidebar-item" :class="{ active: currentHash === 'deployment' }" @click="navTo('deployment')">
                  <img :src="icon('cloud_done', '#475569')" class="nav-icon" alt="" />
                  <span>Déploiement & Scalabilité</span>
                  <img v-if="isLocked('deployment_profile')" :src="icon('lock', '#94a3b8')" class="ms-auto" style="width: 14px; height: 14px;" title="Verrouillé par votre hébergeur" alt="" />
                </a>
                <a v-if="!isHidden('workers')" href="#/services" class="ds-sidebar-item" :class="{ active: ['services', 'server'].includes(currentHash) }" @click="navTo('services')">
                  <img :src="icon('dns', '#475569')" class="nav-icon" alt="" />
                  <span>Serveur ASGI & Workers</span>
                  <img v-if="isLocked('workers')" :src="icon('lock', '#94a3b8')" class="ms-auto" style="width: 14px; height: 14px;" title="Verrouillé par votre hébergeur" alt="" />
                </a>
                <a v-if="!isHidden('cache')" href="#/cache" class="ds-sidebar-item" :class="{ active: currentHash === 'cache' }" @click="navTo('cache')">
                  <img :src="icon('speed', '#475569')" class="nav-icon" alt="" />
                  <span>Performance & Cache</span>
                  <img v-if="isLocked('cache')" :src="icon('lock', '#94a3b8')" class="ms-auto" style="width: 14px; height: 14px;" title="Verrouillé par votre hébergeur" alt="" />
                </a>
                <a v-if="!isHidden('tasks')" href="#/tasks" class="ds-sidebar-item" :class="{ active: currentHash === 'tasks' }" @click="navTo('tasks')">
                  <img :src="icon('schedule', '#475569')" class="nav-icon" alt="" />
                  <span>Tâches Asynchrones</span>
                  <img v-if="isLocked('tasks')" :src="icon('lock', '#94a3b8')" class="ms-auto" style="width: 14px; height: 14px;" title="Verrouillé par votre hébergeur" alt="" />
                </a>
                <a v-if="!isHidden('storage')" href="#/storage" class="ds-sidebar-item" :class="{ active: currentHash === 'storage' }" @click="navTo('storage')">
                  <img :src="icon('folder_open', '#475569')" class="nav-icon" alt="" />
                  <span>Stockage & Fichiers</span>
                  <img v-if="isLocked('storage')" :src="icon('lock', '#94a3b8')" class="ms-auto" style="width: 14px; height: 14px;" title="Verrouillé par votre hébergeur" alt="" />
                </a>
                <a href="/admin/base/settings/hub" class="ds-sidebar-item">
                  <img :src="icon('hub', '#475569')" class="nav-icon" alt="" />
                  <span>MELODI Hub & Télémétrie</span>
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
