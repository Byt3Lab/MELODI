// @ts-nocheck
import { MelodiStore } from '/static/base/melodiJS/index.js';

export const store = new MelodiStore({
  state: {
    settings: {},
    services: [],
    currencies: [],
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
    SET_CURRENCIES(state, data) {
      state.currencies = data || [];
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
    async fetchAll({ commit }) {
      commit('SET_LOADING', true);
      commit('SET_ERROR', null);
      try {
        const [sRes, srvRes, cRes] = await Promise.all([
          window.melodi.api.get('/api/base/settings'),
          window.melodi.api.get('/api/base/settings/services'),
          window.melodi.api.get('/api/base/settings/currencies'),
        ]);
        if (sRes && sRes.data && sRes.data.success) commit('SET_SETTINGS', sRes.data.data);
        if (srvRes && srvRes.data && srvRes.data.success) commit('SET_SERVICES', srvRes.data.data);
        if (cRes && cRes.data && cRes.data.success) commit('SET_CURRENCIES', cRes.data.data);
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur lors du chargement des paramètres');
      } finally {
        commit('SET_LOADING', false);
      }
    },

    async saveSettings({ commit, dispatch }, settingsData) {
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.post('/api/base/settings', settingsData);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Paramètres sauvegardés');
          dispatch('fetchAll');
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
  },
});
