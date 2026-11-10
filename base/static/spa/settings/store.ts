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
    rates: [],
    websites: [],
    activeWebSite: 'base',
    authExtensions: { filters: [], middlewares: [], extensions: [] },
    storageSettings: { default_backend: 'local', active_backends: [], all_backends: [], local_path: './storage' },
    cacheStats: { driver: 'memory', keys_count: 0, hit_ratio: 0, memory_usage_mb: 0, status: 'actif' },
    geoData: { countries: [], timezones: [], timezones_by_country: {} },
    geoCountries: [],
    geoRegions: [],
    geoCities: [],
    geoZones: [],
    smtpAccounts: [],
    taxesData: { zones: [], taxes: [], rules: [], countries: [] },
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
    SET_RATES(state, data) {
      state.rates = data || [];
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
    SET_GEO_COUNTRIES(state, data) {
      state.geoCountries = data || [];
    },
    SET_GEO_REGIONS(state, data) {
      state.geoRegions = data || [];
    },
    SET_GEO_CITIES(state, data) {
      state.geoCities = data || [];
    },
    SET_GEO_ZONES(state, data) {
      state.geoZones = data || [];
    },
    SET_SMTP_ACCOUNTS(state, data) {
      state.smtpAccounts = data || [];
    },
    SET_TAXES_DATA(state, data) {
      state.taxesData = data || { zones: [], taxes: [], rules: [], countries: [] };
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
        dispatch('fetchCurrencies'),
        dispatch('fetchGeoData'),
        dispatch('fetchWebSites'),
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
      } catch (e) {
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
      } catch (e) {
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
        console.error('Erreur chargement geo-data', e);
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

    async fetchCurrencies({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/currencies');
        const list = extractList(res);
        const defaultCurr = (res && res.default_currency) ||
                            (res && res.data && res.data.default_currency) ||
                            'XAF';
        commit('SET_CURRENCIES', {
          currencies: list,
          defaultCurrency: defaultCurr,
        });
      } catch (e) {
        console.error('Erreur chargement devises', e);
      }
    },

    async setDefaultCurrency({ commit, dispatch }, currencyCode) {
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.post('/api/base/settings/currencies/set-default', { code: currencyCode });
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || `Devise par défaut définie sur ${currencyCode}`);
          dispatch('fetchCurrencies');
          dispatch('fetchSettings');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur changement devise par défaut');
          return false;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async saveCurrency({ commit, dispatch }, form) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/currencies', form);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Devise enregistrée');
          dispatch('fetchCurrencies');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur enregistrement devise');
          return false;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async deleteCurrency({ commit, dispatch }, code) {
      try {
        const res = await window.melodi.api.delete(`/api/base/settings/currencies?code=${code}`);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', 'Devise supprimée');
          dispatch('fetchCurrencies');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur suppression devise');
          return false;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async fetchRates({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/currencies/rates');
        const list = extractList(res);
        commit('SET_RATES', list);
      } catch (e) {
        console.error('Erreur chargement taux', e);
      }
    },

    async saveRate({ commit, dispatch }, form) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/currencies/rates', form);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', 'Taux de change enregistré');
          dispatch('fetchRates');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur enregistrement taux');
          return false;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async deleteRate({ commit, dispatch }, fromCurr, toCurr) {
      try {
        const res = await window.melodi.api.delete(`/api/base/settings/currencies/rates?from_currency=${fromCurr}&to_currency=${toCurr}`);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', 'Taux de change supprimé');
          dispatch('fetchRates');
          return true;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur suppression');
      }
    },

    async fetchAuthExtensions({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/auth-extensions');
        commit('SET_AUTH_EXTENSIONS', extractData(res, { filters: [], middlewares: [], extensions: [] }));
      } catch (e) {
        console.error('Erreur chargement extensions auth', e);
      }
    },

    async toggleAuthExtension({ commit, dispatch }, { id, type, enabled }) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/auth-extensions/toggle', { id, type, enabled });
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Statut mis à jour');
          dispatch('fetchAuthExtensions');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur mise à jour');
          return false;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async fetchStorageSettings({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/storage');
        commit('SET_STORAGE_SETTINGS', extractData(res, {}));
      } catch (e) {
        console.error('Erreur chargement stockage', e);
      }
    },

    async saveStorageSettings({ commit, dispatch }, data) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/storage', data);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Paramètres de stockage enregistrés');
          dispatch('fetchStorageSettings');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur enregistrement stockage');
          return false;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async fetchCacheStats({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/cache/stats');
        commit('SET_CACHE_STATS', extractData(res, {}));
      } catch (e) {
        console.error('Erreur chargement cache stats', e);
      }
    },

    async clearCache({ commit, dispatch }) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/cache/clear');
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Cache système purgé');
          dispatch('fetchCacheStats');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur purge cache');
          return false;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async fetchSmtpAccounts({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/smtp-accounts');
        commit('SET_SMTP_ACCOUNTS', extractList(res));
      } catch (e) {
        console.error('Erreur chargement comptes SMTP', e);
      }
    },

    async saveSmtpAccount({ commit, dispatch }, form) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/smtp-accounts', form);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Compte SMTP enregistré');
          dispatch('fetchSmtpAccounts');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur enregistrement SMTP');
          return false;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async deleteSmtpAccount({ commit, dispatch }, smtpId) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/smtp-accounts/delete', { smtp_id: smtpId });
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Compte SMTP supprimé');
          dispatch('fetchSmtpAccounts');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur suppression SMTP');
          return false;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async sendTestEmail({ commit }, email) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/email/test', { email });
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || `Email envoyé à ${email}`);
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Échec envoi email test');
          return false;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur envoi email test');
        return false;
      }
    },

    async fetchTaxes({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/taxes');
        commit('SET_TAXES_DATA', extractData(res, { zones: [], taxes: [], rules: [], countries: [] }));
      } catch (e) {
        console.error('Erreur chargement taxes', e);
      }
    },

    async saveTax({ commit, dispatch }, form) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/taxes', form);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Taxe enregistrée');
          dispatch('fetchTaxes');
          return true;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur enregistrement taxe');
      }
      return false;
    },

    async deleteTax({ commit, dispatch }, taxId) {
      try {
        const res = await window.melodi.api.delete(`/api/base/settings/taxes?tax_id=${taxId}`);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', 'Taxe supprimée');
          dispatch('fetchTaxes');
          return true;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur suppression taxe');
      }
      return false;
    },

    async saveTaxZone({ commit, dispatch }, form) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/tax-zones', form);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Zone fiscale enregistrée');
          dispatch('fetchTaxes');
          return true;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur enregistrement zone fiscale');
      }
      return false;
    },

    async deleteTaxZone({ commit, dispatch }, taxZoneId) {
      try {
        const res = await window.melodi.api.delete(`/api/base/settings/tax-zones?tax_zone_id=${taxZoneId}`);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', 'Zone fiscale supprimée');
          dispatch('fetchTaxes');
          return true;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur suppression zone');
      }
      return false;
    },

    async saveTaxRule({ commit, dispatch }, form) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/tax-rules', form);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Règle fiscale enregistrée');
          dispatch('fetchTaxes');
          return true;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur enregistrement règle');
      }
      return false;
    },

    async deleteTaxRule({ commit, dispatch }, taxRuleId) {
      try {
        const res = await window.melodi.api.delete(`/api/base/settings/tax-rules?tax_rule_id=${taxRuleId}`);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', 'Règle fiscale supprimée');
          dispatch('fetchTaxes');
          return true;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur suppression règle');
      }
      return false;
    },

    async fetchProcessManager({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/process-manager');
        commit('SET_PM_STATUS', extractData(res));
      } catch (e) {
        console.error('Erreur chargement PM', e);
      }
    },

    async reloadProcessManager({ commit, dispatch }) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/process-manager/reload');
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Superviseur rechargé');
          dispatch('fetchProcessManager');
          return true;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur rechargement PM');
      }
      return false;
    },

    async fetchWebSocket({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/websocket/status');
        commit('SET_WS_STATUS', extractData(res));
      } catch (e) {
        console.error('Erreur chargement WebSocket', e);
      }
    },

    async pingWebSocket({ commit }) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/websocket/test-ping');
        const data = extractData(res);
        if (data) {
          return data;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur WS Ping');
      }
      return null;
    },

    async fetchLicense({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/license');
        commit('SET_LICENSE_INFO', extractData(res));
      } catch (e) {
        console.error('Erreur chargement licence', e);
      }
    },

    async activateLicense({ commit, dispatch }, licenseKey) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/license/activate', { license_key: licenseKey });
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Licence activée avec succès');
          dispatch('fetchLicense');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Échec activation licence');
          return false;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur activation');
        return false;
      }
    },

    async syncHub({ commit, dispatch }) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/hub/sync');
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Synchronisation avec le Hub MELODI réussie');
          dispatch('fetchLicense');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur synchronisation hub');
          return false;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async fetchServerMetrics({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/settings/server-metrics');
        commit('SET_SERVER_METRICS', extractData(res));
      } catch (e) {
        console.error('Erreur métriques serveur', e);
      }
    },

    async saveServerWorkers({ commit, dispatch }, workers) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/server-workers', { num_workers: workers });
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Workers enregistrés');
          dispatch('fetchServerMetrics');
          dispatch('fetchSettings');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur enregistrement workers');
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
      }
      return false;
    },

    async testConnection({ commit }, payload) {
      try {
        const res = await window.melodi.api.post('/api/base/settings/test-connection', payload);
        return res && res.data ? res.data : { success: false, message: 'Réponse vide' };
      } catch (e) {
        return { success: false, message: e.message || 'Erreur lors du test de connexion' };
      }
    },

    // ─── Geo Actions ──────────────────────────────────────────────────────────

    async fetchGeoCountries({ commit }, search = '') {
      try {
        const query = search ? `?search=${encodeURIComponent(search)}` : '';
        const res = await window.melodi.api.get(`/api/base/geo/countries${query}`);
        const list = extractList(res);
        commit('SET_GEO_COUNTRIES', list);
        return list;
      } catch (e) {
        console.error('Erreur chargement pays', e);
      }
      return [];
    },

    async saveGeoCountry({ commit, dispatch }, form) {
      try {
        const res = await window.melodi.api.post('/api/base/geo/countries', form);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Pays enregistré');
          dispatch('fetchGeoCountries');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur enregistrement pays');
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
      }
      return false;
    },

    async deleteGeoCountry({ commit, dispatch }, codeIso) {
      try {
        const res = await window.melodi.api.delete(`/api/base/geo/countries?country_id=${codeIso}`);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', 'Pays supprimé');
          dispatch('fetchGeoCountries');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur suppression pays');
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur suppression pays');
      }
      return false;
    },

    async fetchGeoRegions({ commit }, countryId) {
      try {
        if (!countryId) {
          commit('SET_GEO_REGIONS', []);
          return [];
        }
        const res = await window.melodi.api.get(`/api/base/geo/countries/${countryId}/regions`);
        const list = extractList(res);
        commit('SET_GEO_REGIONS', list);
        return list;
      } catch (e) {
        console.error('Erreur chargement régions', e);
      }
      return [];
    },

    async saveGeoRegion({ commit, dispatch }, form) {
      try {
        const res = await window.melodi.api.post('/api/base/geo/regions', form);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Région enregistrée');
          if (form.country_id) {
            dispatch('fetchGeoRegions', form.country_id);
          }
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur enregistrement région');
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
      }
      return false;
    },

    async deleteGeoRegion({ commit, dispatch }, { regionId, countryId }) {
      try {
        const res = await window.melodi.api.delete(`/api/base/geo/regions?region_id=${regionId}`);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', 'Région supprimée');
          if (countryId) {
            dispatch('fetchGeoRegions', countryId);
          }
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur suppression région');
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur suppression région');
      }
      return false;
    },

    async fetchGeoCities({ commit }, regionId) {
      try {
        if (!regionId) {
          commit('SET_GEO_CITIES', []);
          return [];
        }
        const res = await window.melodi.api.get(`/api/base/geo/regions/${regionId}/cities`);
        const list = extractList(res);
        commit('SET_GEO_CITIES', list);
        return list;
      } catch (e) {
        console.error('Erreur chargement villes', e);
      }
      return [];
    },

    async saveGeoCity({ commit, dispatch }, form) {
      try {
        const res = await window.melodi.api.post('/api/base/geo/cities', form);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Ville enregistrée');
          if (form.region_id) {
            dispatch('fetchGeoCities', form.region_id);
          }
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur enregistrement ville');
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
      }
      return false;
    },

    async deleteGeoCity({ commit, dispatch }, { cityId, regionId }) {
      try {
        const res = await window.melodi.api.delete(`/api/base/geo/cities?city_id=${cityId}`);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', 'Ville supprimée');
          if (regionId) {
            dispatch('fetchGeoCities', regionId);
          }
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur suppression ville');
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur suppression ville');
      }
      return false;
    },

    async fetchGeoZones({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/geo/zones');
        const list = extractList(res);
        commit('SET_GEO_ZONES', list);
        return list;
      } catch (e) {
        console.error('Erreur chargement zones', e);
      }
      return [];
    },

    async saveGeoZone({ commit, dispatch }, form) {
      try {
        const res = await window.melodi.api.post('/api/base/geo/zones', form);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Zone géographique enregistrée');
          dispatch('fetchGeoZones');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur enregistrement zone');
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
      }
      return false;
    },

    async deleteGeoZone({ commit, dispatch }, zoneId) {
      try {
        const res = await window.melodi.api.delete(`/api/base/geo/zones?zone_id=${zoneId}`);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', 'Zone supprimée');
          dispatch('fetchGeoZones');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur suppression zone');
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur suppression zone');
      }
      return false;
    },

  },
});
