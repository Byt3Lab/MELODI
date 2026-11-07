// @ts-nocheck
import { MelodiStore } from '/static/base/melodiJS/index.js';

export const store = new MelodiStore({
  state: {
    users: [],
    roles: [],
    branches: [],
    permissions: [],
    sessions: [],
    logs: [],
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
      state.users = payload.data || [];
    },
    SET_ROLES(state, roles) {
      state.roles = roles || [];
    },
    SET_BRANCHES(state, branches) {
      state.branches = branches || [];
    },
    SET_PERMISSIONS(state, perms) {
      state.permissions = perms || [];
    },
    SET_SESSIONS(state, sessions) {
      state.sessions = sessions || [];
    },
    SET_LOGS(state, logs) {
      state.logs = logs || [];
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
        const [rRes, bRes, pRes] = await Promise.all([
          window.melodi.api.get('/api/base/roles'),
          window.melodi.api.get('/api/base/branches?mode=select'),
          window.melodi.api.get('/api/base/permissions'),
        ]);
        if (rRes && rRes.data && rRes.data.success) commit('SET_ROLES', rRes.data.data);
        if (bRes && bRes.data && bRes.data.success) commit('SET_BRANCHES', bRes.data.data);
        if (pRes && pRes.data && pRes.data.success) commit('SET_PERMISSIONS', pRes.data.data);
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
        if (res && res.data && res.data.success) {
          commit('SET_USERS', res.data);
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur de chargement');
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
        if (res && res.data && res.data.success) {
          return res.data.data;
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

        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Enregistré');
          dispatch('fetchUsers');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur lors de l’enregistrement');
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
        if (res && res.data && res.data.success) {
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
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Utilisateur supprimé');
          dispatch('fetchUsers');
          return true;
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur lors de la suppression');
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
        if (res && res.data && res.data.success) {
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
        if (res && res.data && res.data.success) {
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
        if (res && res.data && res.data.success) {
          commit('SET_SESSIONS', res.data.data);
        }
      } catch (e) {
        console.warn('Sessions load failed', e);
      }
    },

    async fetchLogs({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/activity-logs');
        if (res && res.data && res.data.success) {
          commit('SET_LOGS', res.data.data);
        }
      } catch (e) {
        console.warn('Logs load failed', e);
      }
    },
  },
});
