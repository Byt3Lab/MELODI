// @ts-nocheck
import { MelodiStore } from '/static/base/melodiJS/index.js';

export const store = new MelodiStore({
  state: {
    themes: [],
    orgTheme: 'melodi',
    languages: [],
    loading: false,
    error: null,
    successMessage: null,
  },

  mutations: {
    SET_THEMES(state, data) {
      state.themes = data.data || [];
      state.orgTheme = data.org_theme || 'melodi';
    },
    SET_LANGUAGES(state, data) {
      state.languages = data || [];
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
    async fetchThemes({ commit }) {
      commit('SET_LOADING', true);
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.get('/api/base/themes');
        if (res && res.data && res.data.success) {
          commit('SET_THEMES', res.data);
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur lors du chargement des thèmes');
      } finally {
        commit('SET_LOADING', false);
      }
    },

    async setOrgTheme({ commit, dispatch }, themeName) {
      try {
        const res = await window.melodi.api.post('/api/base/themes/set-org', { theme: themeName });
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', `Thème ${themeName} défini comme défaut`);
          dispatch('fetchThemes');
          return true;
        }
        return false;
      } catch (e) {
        commit('SET_ERROR', e.message);
        return false;
      }
    },

    async saveTheme({ commit, dispatch }, themeData) {
      try {
        const res = await window.melodi.api.post('/api/base/themes', themeData);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Thème enregistré');
          dispatch('fetchThemes');
          return true;
        }
        return false;
      } catch (e) {
        commit('SET_ERROR', e.message);
        return false;
      }
    },

    async deleteTheme({ commit, dispatch }, themeName) {
      try {
        const res = await window.melodi.api.delete(`/api/base/themes?theme=${encodeURIComponent(themeName)}`);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', 'Thème supprimé');
          dispatch('fetchThemes');
          return true;
        }
        return false;
      } catch (e) {
        commit('SET_ERROR', e.message);
        return false;
      }
    },
  },
});
