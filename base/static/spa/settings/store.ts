// @ts-nocheck
import { MelodiStore } from '/static/base/melodiJS/index.js';

function extractData(res: any, fallback: any = null): any {
  if (res === null || res === undefined) return fallback;
  let cur = res;
  if (cur && typeof cur === 'object' && 'data' in cur && cur.data !== undefined) {
    cur = cur.data;
  }
  if (cur && typeof cur === 'object' && 'data' in cur && cur.data !== undefined) {
    return cur.data;
  }
  return cur !== undefined ? cur : fallback;
}

function extractList(res: any): any[] {
  if (Array.isArray(res)) return res;
  if (res && Array.isArray(res.data)) return res.data;
  if (res && res.data && Array.isArray(res.data.data)) return res.data.data;
  const d = extractData(res);
  if (Array.isArray(d)) return d;
  if (d && Array.isArray(d.items)) return d.items;
  return [];
}

export const store = new MelodiStore({
  state: {
    settings: {},
    services: [],
    authExtensions: { filters: [], middlewares: [], extensions: [] },
    cacheStats: { driver: 'memory', keys_count: 0, hit_ratio: 0, memory_usage_mb: 0, status: 'actif' },
    geoData: { countries: [], timezones: [], timezones_by_country: {} },
    serverMetrics: null,
    deploymentProfile: null,
    deploymentValidation: null,
    hostingPolicy: {
      enabled: false,
      source: 'none',
      ui_mode: 'readonly',
      provider: { name: '', support_url: '', message: '' },
      locks: {},
      enforce: {},
    },
    websites: [],
    activeWebSite: 'base',
    storageProviders: [],
    storageActiveIds: ['local'],
    storageDefaultId: 'local',
    storageCanWrite: false,
    storageLoading: false,
    loading: false,
    error: null,
    successMessage: null,
  },

  mutations: {
    SET_SETTINGS(state, data) {
      state.settings = data || {};
    },
    SET_SERVICES(state, data) {
      state.services = data || [];
    },
    SET_AUTH_EXTENSIONS(state, data) {
      state.authExtensions = data || { filters: [], middlewares: [], extensions: [] };
    },
    SET_CACHE_STATS(state, data) {
      state.cacheStats = data || {};
    },
    SET_WEBSITES(state, payload) {
      if (!payload) {
        state.websites = [];
        state.activeWebSite = 'base';
        return;
      }
      const sites = payload.sites || (Array.isArray(payload) ? payload : []);
      const activeSite = payload.active_site || payload.activeWebSite || 'base';
      state.websites = sites.map((s) => ({
        ...s,
        is_active: s.module_name === activeSite,
      }));
      state.activeWebSite = activeSite;
    },
    SET_GEO_DATA(state, data) {
      state.geoData = data || { countries: [], timezones: [], timezones_by_country: {} };
    },
    SET_SERVER_METRICS(state, data) {
      state.serverMetrics = data;
    },
    SET_STORAGE_PROVIDERS(state, payload) {
      if (!payload) {
        state.storageProviders = [];
        state.storageActiveIds = ['local'];
        state.storageDefaultId = 'local';
        state.storageCanWrite = false;
        return;
      }
      state.storageProviders = Array.isArray(payload.providers) ? payload.providers : [];
      state.storageActiveIds = Array.isArray(payload.active_ids) ? payload.active_ids : ['local'];
      state.storageDefaultId = payload.default_id || 'local';
      state.storageCanWrite = Boolean(payload.can_write);
    },
    SET_STORAGE_LOADING(state, val) {
      state.storageLoading = Boolean(val);
    },
    SET_DEPLOYMENT_PROFILE(state, data) {
      state.deploymentProfile = data || null;
      if (data && data.validation) {
        state.deploymentValidation = data.validation;
      }
      if (data && data.hosting) {
        state.hostingPolicy = data.hosting;
      }
    },
    SET_HOSTING_POLICY(state, data) {
      if (data && typeof data === 'object') {
        state.hostingPolicy = {
          enabled: !!data.enabled,
          source: data.source || 'none',
          ui_mode: data.ui_mode || 'readonly',
          provider: data.provider || { name: '', support_url: '', message: '' },
          locks: data.locks || {},
          enforce: data.enforce || {},
        };
      }
    },
    SET_DEPLOYMENT_VALIDATION(state, data) {
      state.deploymentValidation = data || null;
    },
    SET_LOADING(state, val) {
      state.loading = !!val;
    },
    SET_ERROR(state, err) {
      state.error = err;
    },
    SET_SUCCESS_MESSAGE(state, msg) {
      state.successMessage = msg;
    },
  },

  actions: {
    async fetchAll({ dispatch }) {
      await Promise.allSettled([
        dispatch('fetchSettings'),
        dispatch('fetchServices'),
        dispatch('fetchGeoData'),
      ]);
    },

    async fetchSettings({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings');
        const data = extractData(res);
        if (data) {
          commit('SET_SETTINGS', data);
          if (data.hosting) {
            commit('SET_HOSTING_POLICY', data.hosting);
          }
          return data;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur chargement paramètres');
      }
      return null;
    },

    async fetchHostingPolicy({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/hosting');
        const data = extractData(res);
        if (data) {
          commit('SET_HOSTING_POLICY', data);
          return data;
        }
      } catch (e: any) {
        // Silencieux si non disponible
      }
      return null;
    },

    async saveSettings({ commit, dispatch }, settingsData) {
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.post('/api/base/settings', settingsData);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Paramètres enregistrés avec succès');
          dispatch('fetchSettings');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur lors de la sauvegarde');
          return false;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async fetchServices({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/services');
        const list = extractList(res);
        commit('SET_SERVICES', list);
      } catch (e) {
        console.error('Erreur chargement services', e);
      }
    },

    async fetchGeoData({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/geo-data');
        const data = extractData(res);
        if (data) {
          commit('SET_GEO_DATA', data);
        }
      } catch (e) {
        // Fallback silencieux
      }
    },

    async fetchAuthExtensions({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/auth-extensions');
        const data = extractData(res, { filters: [], middlewares: [], extensions: [] });
        commit('SET_AUTH_EXTENSIONS', data);
      } catch (e) {
        console.error('Erreur auth extensions', e);
      }
    },

    async toggleAuthExtension({ commit, dispatch }, { type, name, enable }) {
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.post('/api/base/settings/auth-extensions/toggle', {
          type,
          name,
          enable,
        });
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Extension mise à jour');
          dispatch('fetchAuthExtensions');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur mise à jour');
          return false;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async fetchCacheStats({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/cache/stats');
        const data = extractData(res);
        commit('SET_CACHE_STATS', data);
      } catch (e) {
        console.error('Erreur cache', e);
      }
    },

    async clearCache({ commit, dispatch }) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/cache/clear', {});
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', 'Cache vidé avec succès !');
          dispatch('fetchCacheStats');
          return true;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur lors du vidage du cache');
      }
      return false;
    },

    async fetchServerMetrics({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/server-metrics');
        const data = extractData(res);
        commit('SET_SERVER_METRICS', data);
        return data;
      } catch (e) {
        console.error('Erreur métriques serveur', e);
      }
      return null;
    },

    async saveServerWorkers({ commit, dispatch }, numWorkers) {
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.post('/api/base/settings/server-workers', {
          num_workers: numWorkers,
        });
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Configuration des workers enregistrée');
          dispatch('fetchSettings');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur enregistrement workers');
          return false;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async testConnection({ commit }, payload) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/test-connection', payload);
        return res && res.data ? res.data : { success: false, message: 'Réponse vide' };
      } catch (e: any) {
        return { success: false, message: e.message || 'Erreur lors du test de connexion' };
      }
    },

    async fetchWebSites({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/web-sites');
        const payload = (res && res.data && (res.data.sites || Array.isArray(res.data)))
          ? res.data
          : (res && (res.sites || Array.isArray(res)))
            ? res
            : (res && res.data)
              ? res.data
              : null;
        if (payload) {
          commit('SET_WEBSITES', payload);
        }
      } catch (e) {
        console.error('Erreur chargement web-sites', e);
      }
    },

    async setActiveWebSite({ commit, dispatch }, moduleName) {
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.post('/api/base/settings/web-sites/set-active', { module_name: moduleName });
        const success = (res && res.success !== false) || (res && res.data && res.data.success !== false);
        if (success) {
          const msg = (res && res.message) || (res && res.data && res.data.message) || `Site web par défaut défini sur '${moduleName}'`;
          commit('SET_SUCCESS_MESSAGE', msg);
          await dispatch('fetchWebSites');
          return true;
        } else {
          const err = (res && res.error) || (res && res.data && res.data.error) || 'Erreur définition site par défaut';
          commit('SET_ERROR', typeof err === 'string' ? err : (err.message || 'Erreur définition site par défaut'));
          return false;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async setDefaultWebSite({ dispatch }, moduleName) {
      return dispatch('setActiveWebSite', moduleName);
    },

    async clearActiveWebSite({ commit, dispatch }) {
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.post('/api/base/settings/web-sites/clear', {});
        const success = (res && res.success !== false) || (res && res.data && res.data.success !== false);
        if (success) {
          const msg = (res && res.message) || (res && res.data && res.data.message) || 'Site réinitialisé sur le portail par défaut';
          commit('SET_SUCCESS_MESSAGE', msg);
          await dispatch('fetchWebSites');
          return true;
        } else {
          const err = (res && res.error) || (res && res.data && res.data.error) || 'Erreur réinitialisation site';
          commit('SET_ERROR', typeof err === 'string' ? err : (err.message || 'Erreur réinitialisation site'));
          return false;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async fetchDeploymentProfile({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/deployment-profile');
        const data = extractData(res);
        if (data) {
          commit('SET_DEPLOYMENT_PROFILE', data);
          return data;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Impossible de charger le profil de déploiement');
      }
      return null;
    },

    async validateDeploymentProfile({ commit }, payload) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/deployment-profile/validate', payload || {});
        const data = extractData(res);
        if (data) {
          commit('SET_DEPLOYMENT_VALIDATION', data);
          return data;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur lors de la validation du profil');
      }
      return null;
    },

    async saveDeploymentProfile({ commit, dispatch }, payload) {
      commit('SET_ERROR', null);
      commit('SET_SUCCESS_MESSAGE', null);
      try {
        const res = await window.melodi.api.post('/api/base/settings/deployment-profile', payload || {});
        const success = (res && res.success !== false) && !(res && res.data && res.data.success === false);
        if (success) {
          const msg = (res && res.message) || (res && res.data && res.data.message) || 'Mode de déploiement mis à jour avec succès.';
          commit('SET_SUCCESS_MESSAGE', msg);
          await dispatch('fetchDeploymentProfile');
          return true;
        }
        const err = (res && res.error) || (res && res.data && res.data.error) || 'Prérequis non satisfaits pour ce mode.';
        if (res && res.validation) {
          commit('SET_DEPLOYMENT_VALIDATION', res.validation);
        } else if (res && res.data && res.data.validation) {
          commit('SET_DEPLOYMENT_VALIDATION', res.data.validation);
        }
        commit('SET_ERROR', typeof err === 'string' ? err : (err.message || 'Erreur sauvegarde profil'));
        return false;
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async fetchStorageProviders({ commit }) {
      commit('SET_STORAGE_LOADING', true);
      try {
        const res = await window.melodi.api.get('/api/base/settings/storage/providers');
        const data = extractData(res);
        if (data) {
          commit('SET_STORAGE_PROVIDERS', data);
          return data;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Impossible de charger les fournisseurs de stockage');
      } finally {
        commit('SET_STORAGE_LOADING', false);
      }
      return null;
    },

    async toggleStorageProvider({ commit }, payload: { id: string; enabled: boolean }) {
      commit('SET_ERROR', null);
      commit('SET_SUCCESS_MESSAGE', null);
      try {
        const res = await window.melodi.api.post('/api/base/settings/storage/providers/toggle', payload);
        const data = extractData(res);
        if (data) {
          commit('SET_STORAGE_PROVIDERS', data);
        }
        commit('SET_SUCCESS_MESSAGE', (res && res.message) || 'Statut du fournisseur de stockage mis à jour.');
        return true;
      } catch (e: any) {
        commit('SET_ERROR', (e && e.data && e.data.error) || e.message || 'Erreur lors de la mise à jour du fournisseur.');
        return false;
      }
    },

    async setDefaultStorageProvider({ commit }, providerId: string) {
      commit('SET_ERROR', null);
      commit('SET_SUCCESS_MESSAGE', null);
      try {
        const res = await window.melodi.api.post('/api/base/settings/storage/providers/default', { id: providerId });
        const data = extractData(res);
        if (data) {
          commit('SET_STORAGE_PROVIDERS', data);
        }
        commit('SET_SUCCESS_MESSAGE', (res && res.message) || 'Fournisseur de stockage par défaut mis à jour.');
        return true;
      } catch (e: any) {
        commit('SET_ERROR', (e && e.data && e.data.error) || e.message || 'Erreur lors du changement de fournisseur par défaut.');
        return false;
      }
    },
  },
});
