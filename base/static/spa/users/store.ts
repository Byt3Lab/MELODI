// @ts-nocheck
import { MelodiStore } from '/static/base/melodiJS/index.js';

export const store = new MelodiStore({
  state: {
    users: [],
    roles: [],
    permissions: [],
    languages: [],
    timezones: [],
    sessions: [],
    logs: [],
    activityLogs: [],
    loading: false,
    error: null,
    successMessage: null,
    filters: {
      search: '',
      role: '',
      status: '',
    },
  },

  mutations: {
    SET_USERS(state, payload) {
      if (Array.isArray(payload)) {
        state.users = payload;
      } else if (payload && Array.isArray(payload.data)) {
        state.users = payload.data;
      } else {
        state.users = [];
      }
    },
    SET_ROLES(state, roles) {
      state.roles = Array.isArray(roles) ? roles : (roles && Array.isArray(roles.data) ? roles.data : []);
    },
    SET_PERMISSIONS(state, perms) {
      state.permissions = Array.isArray(perms) ? perms : (perms && Array.isArray(perms.data) ? perms.data : []);
    },
    SET_LANGUAGES(state, langs) {
      state.languages = Array.isArray(langs) ? langs : (langs && Array.isArray(langs.languages) ? langs.languages : []);
    },
    SET_TIMEZONES(state, timezones) {
      state.timezones = Array.isArray(timezones) ? timezones : (timezones && Array.isArray(timezones.timezones) ? timezones.timezones : []);
    },
    SET_SESSIONS(state, sessions) {
      state.sessions = Array.isArray(sessions) ? sessions : (sessions && Array.isArray(sessions.data) ? sessions.data : []);
    },
    SET_LOGS(state, logs) {
      const list = Array.isArray(logs) ? logs : (logs && Array.isArray(logs.data) ? logs.data : []);
      state.logs = list;
      state.activityLogs = list;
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
    UPDATE_FILTERS(state, partial) {
      state.filters = { ...state.filters, ...partial };
    },
  },

  actions: {
    async fetchMetadata({ commit }) {
      try {
        const [rRes, pRes, lRes, gRes] = await Promise.allSettled([
          window.melodi.api.get('/api/base/roles'),
          window.melodi.api.get('/api/base/permissions'),
          window.melodi.api.get('/api/base/languages'),
          window.melodi.api.get('/api/base/settings/geo-data'),
        ]);
        if (rRes.status === 'fulfilled' && rRes.value) {
          const rList = Array.isArray(rRes.value) ? rRes.value : (rRes.value.data || []);
          commit('SET_ROLES', rList);
        }
        if (pRes.status === 'fulfilled' && pRes.value) {
          const pList = Array.isArray(pRes.value) ? pRes.value : (pRes.value.data || []);
          commit('SET_PERMISSIONS', pList);
        }
        if (lRes.status === 'fulfilled' && lRes.value) {
          const lData = lRes.value?.data || lRes.value;
          const lList = lData?.languages || lData || [];
          commit('SET_LANGUAGES', lList);
        }
        if (gRes.status === 'fulfilled' && gRes.value) {
          const gData = gRes.value?.data || gRes.value;
          const tzList = gData?.timezones || [];
          commit('SET_TIMEZONES', tzList);
        }
      } catch (e) {
        console.warn('Metadata load error', e);
      }
    },

    async fetchUsers({ commit, state }) {
      commit('SET_LOADING', true);
      commit('SET_ERROR', null);
      try {
        const params = {};
        if (state.filters.search) params.search = state.filters.search;
        if (state.filters.role) params.role = state.filters.role;
        if (state.filters.status) params.status = state.filters.status;

        const res = await window.melodi.api.get('/api/base/users', { params });
        if (res && res.success !== false) {
          commit('SET_USERS', res.data || res);
        } else {
          commit('SET_ERROR', (res && res.error) || 'Erreur de chargement');
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Impossible de joindre le serveur');
      } finally {
        commit('SET_LOADING', false);
      }
    },

    async fetchUserDetail({ commit }, userId) {
      try {
        const res = await window.melodi.api.get('/api/base/users/detail', { params: { user_id: userId } });
        if (res && res.success !== false) {
          return res.data || res;
        }
        return null;
      } catch (e) {
        return null;
      }
    },

    async saveUser({ commit, dispatch }, userData) {
      commit('SET_ERROR', null);
      try {
        const isEdit = !!userData.user_id;
        let res;
        if (isEdit) {
          res = await window.melodi.api.put('/api/base/users', userData);
        } else {
          res = await window.melodi.api.post('/api/base/users', userData);
        }

        if (res && res.success !== false) {
          commit('SET_SUCCESS_MESSAGE', res.message || 'Enregistré');
          dispatch('fetchUsers');
          return true;
        } else {
          commit('SET_ERROR', (res && res.error) || 'Erreur lors de l’enregistrement');
          return false;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async toggleUser({ commit, dispatch }, userId) {
      try {
        const res = await window.melodi.api.post('/api/base/users/toggle', { user_id: userId });
        if (res && res.success !== false) {
          dispatch('fetchUsers');
          return true;
        }
        return false;
      } catch (e) {
        return false;
      }
    },

    async deleteUser({ commit, dispatch }, userId) {
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.delete(`/api/base/users?user_id=${encodeURIComponent(userId)}`);
        if (res && res.success !== false) {
          commit('SET_SUCCESS_MESSAGE', res.message || 'Utilisateur supprimé');
          dispatch('fetchUsers');
          return true;
        } else {
          commit('SET_ERROR', (res && res.error) || 'Erreur lors de la suppression');
          return false;
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur réseau');
        return false;
      }
    },

    async saveRole({ commit, dispatch }, roleData) {
      try {
        const res = await window.melodi.api.post('/api/base/roles', roleData);
        if (res && res.success !== false) {
          dispatch('fetchMetadata');
          return true;
        }
        return false;
      } catch (e) {
        return false;
      }
    },

    async deleteRole({ commit, dispatch }, roleId) {
      try {
        const res = await window.melodi.api.delete(`/api/base/roles?role_id=${encodeURIComponent(roleId)}`);
        if (res && res.success !== false) {
          dispatch('fetchMetadata');
          return true;
        }
        return false;
      } catch (e) {
        return false;
      }
    },

    async fetchSessions({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/sessions');
        if (res && res.success !== false) {
          commit('SET_SESSIONS', res.data || res);
        }
      } catch (e) {
        console.warn('Sessions load failed', e);
      }
    },

    async fetchLogs({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/activity-logs');
        if (res && res.success !== false) {
          commit('SET_LOGS', res.data || res);
        }
      } catch (e) {
        console.warn('Logs load failed', e);
      }
    },

    async fetchActivityLogs({ dispatch }) {
      return dispatch('fetchLogs');
    },
  },
});
