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
    currencies: [],
    defaultCurrency: 'XAF',
    authExtensions: { filters: [], middlewares: [], extensions: [] },
    storageSettings: { default_backend: 'local', active_backends: [], all_backends: [], local_path: './storage' },
    cacheStats: { driver: 'memory', keys_count: 0, hit_ratio: 0, memory_usage_mb: 0, status: 'actif' },
    geoData: { countries: [], timezones: [], timezones_by_country: {} },
    smtpAccounts: [],
    pmStatus: null,
    wsStatus: null,
    serverMetrics: null,
    licenseInfo: null,
    loading: false,
    error: null,
    successMessage: null,
  },

  mutations: {
    SET_SETTINGS(state, data) {
      state.settings = data || {};
      if (data && data.org_currency) {
        state.defaultCurrency = data.org_currency;
      }
    },
    SET_SERVICES(state, data) {
      state.services = data || [];
    },
    SET_CURRENCIES(state, { currencies, defaultCurrency }) {
      state.currencies = currencies || [];
      if (defaultCurrency) {
        state.defaultCurrency = defaultCurrency;
      }
    },
    SET_AUTH_EXTENSIONS(state, data) {
      state.authExtensions = data || { filters: [], middlewares: [], extensions: [] };
    },
    SET_STORAGE_SETTINGS(state, data) {
      state.storageSettings = data || {};
    },
    SET_CACHE_STATS(state, data) {
      state.cacheStats = data || {};
    },
    SET_GEO_DATA(state, data) {
      state.geoData = data || { countries: [], timezones: [], timezones_by_country: {} };
    },
    SET_SMTP_ACCOUNTS(state, data) {
      state.smtpAccounts = data || [];
    },
    SET_PM_STATUS(state, data) {
      state.pmStatus = data;
    },
    SET_WS_STATUS(state, data) {
      state.wsStatus = data;
    },
    SET_SERVER_METRICS(state, data) {
      state.serverMetrics = data;
    },
    SET_LICENSE_INFO(state, data) {
      state.licenseInfo = data;
    },
    SET_LOADING(state, val) {
      state.loading = !!val;
    },
    SET_ERROR(state, msg) {
      state.error = msg;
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
        dispatch('fetchCurrencies'),
        dispatch('fetchGeoData'),
      ]);
    },

    async fetchSettings({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings');
        const data = extractData(res);
        if (data) {
          commit('SET_SETTINGS', data);
          return data;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur chargement paramètres');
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
        // Optionnel si le module melodi_geo est actif ou absent
      }
    },

    async fetchCurrencies({ commit }) {
      try {
        let res = null;
        try {
          res = await window.melodi.api.get('/api/base/currencies');
        } catch {
          res = await window.melodi.api.get('/api/base/settings/currencies');
        }
        const list = extractList(res);
        const defaultCurr = (res && res.default_currency) ||
                            (res && res.data && res.data.default_currency) ||
                            'XAF';
        commit('SET_CURRENCIES', {
          currencies: list,
          defaultCurrency: defaultCurr,
        });
      } catch (e) {
        // Fallback sans bloquer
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

    async fetchStorageSettings({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/storage');
        const data = extractData(res);
        commit('SET_STORAGE_SETTINGS', data);
      } catch (e) {
        console.error('Erreur stockage', e);
      }
    },

    async saveStorageSettings({ commit, dispatch }, form) {
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.post('/api/base/settings/storage', form);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Configuration stockage enregistrée');
          dispatch('fetchStorageSettings');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur sauvegarde stockage');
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

    async fetchSmtpAccounts({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/smtp-accounts');
        const list = extractList(res);
        commit('SET_SMTP_ACCOUNTS', list);
      } catch (e) {
        console.error('Erreur chargement comptes SMTP', e);
      }
    },

    async saveSmtpAccount({ commit, dispatch }, account) {
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.post('/api/base/settings/smtp-accounts', account);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Compte SMTP enregistré');
          dispatch('fetchSmtpAccounts');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur enregistrement');
          return false;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async deleteSmtpAccount({ commit, dispatch }, accountId) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/smtp-accounts/delete', { id: accountId });
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', 'Compte SMTP supprimé');
          dispatch('fetchSmtpAccounts');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur suppression');
          return false;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async testEmail({ commit }, payload) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/email/test', payload);
        return res && res.data ? res.data : { success: false, message: 'Réponse vide' };
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur envoi email test');
        return false;
      }
    },

    async fetchProcessManager({ commit }) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/test-connection', {
          target: 'process_manager',
        });
        const data = res && res.data ? res.data : res;
        commit('SET_PM_STATUS', data);
        return data;
      } catch (e) {
        commit('SET_PM_STATUS', { success: false, message: 'Injoignable' });
      }
      return null;
    },

    async fetchWebSocket({ commit }) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/test-connection', {
          target: 'websocket',
        });
        const data = res && res.data ? res.data : res;
        commit('SET_WS_STATUS', data);
        return data;
      } catch (e) {
        commit('SET_WS_STATUS', { success: false, message: 'Injoignable' });
      }
      return null;
    },

    async fetchLicense({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/license');
        const data = extractData(res);
        commit('SET_LICENSE_INFO', data);
        return data;
      } catch (e) {
        console.error('Erreur licence', e);
      }
      return null;
    },

    async activateLicense({ commit, dispatch }, licenseKey) {
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.post('/api/base/settings/license/activate', {
          license_key: licenseKey,
        });
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Licence activée avec succès !');
          dispatch('fetchLicense');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Clé de licence invalide');
          return false;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur activation');
        return false;
      }
    },

    async syncHub({ commit, dispatch }) {
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.post('/api/base/settings/hub/sync', {});
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Synchronisation avec le Hub réussie !');
          dispatch('fetchLicense');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Échec de synchronisation avec le Hub');
          return false;
        }
      } catch (e: any) {
        commit('SET_ERROR', e.message || 'Erreur de connexion au Hub');
        return false;
      }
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
  },
});
