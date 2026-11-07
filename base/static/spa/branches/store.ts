// @ts-nocheck
import { MelodiStore } from '/static/base/melodiJS/index.js';

export const store = new MelodiStore({
  state: {
    branches: [],
    total: 0,
    orgBranchId: null,
    types: [],
    loading: false,
    error: null,
    successMessage: null,
    filters: {
      search: '',
      type: '',
      status: '',
      country: '',
      currency: '',
    },
  },

  mutations: {
    SET_BRANCHES(state, payload) {
      state.branches = payload.data || [];
      state.total = payload.total || state.branches.length;
      if (payload.org_branch_id) {
        state.orgBranchId = payload.org_branch_id;
      }
    },
    SET_TYPES(state, types) {
      state.types = types || [];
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
    async fetchTypes({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/branches/types');
        if (res && res.data && res.data.success) {
          commit('SET_TYPES', res.data.data);
        }
      } catch (e) {
        console.warn('Failed to fetch branch types', e);
      }
    },

    async fetchBranches({ commit, state }) {
      commit('SET_LOADING', true);
      commit('SET_ERROR', null);
      try {
        const params = {};
        if (state.filters.search) params.search = state.filters.search;
        if (state.filters.type) params.type = state.filters.type;
        if (state.filters.status) params.status = state.filters.status;
        if (state.filters.country) params.country = state.filters.country;
        if (state.filters.currency) params.currency = state.filters.currency;

        const res = await window.melodi.api.get('/api/base/branches', { params });
        if (res && res.data && res.data.success) {
          commit('SET_BRANCHES', res.data);
        } else {
          commit('SET_ERROR', (res && res.data && res.data.error) || 'Erreur lors du chargement des agences');
        }
      } catch (e) {
        commit('SET_ERROR', e.message || 'Impossible de joindre le serveur');
      } finally {
        commit('SET_LOADING', false);
      }
    },

    async fetchBranchDetail({ commit }, branchId) {
      try {
        const res = await window.melodi.api.get('/api/base/branches/detail', {
          params: { branch_id: branchId },
        });
        if (res && res.data && res.data.success) {
          return res.data.data;
        }
        return null;
      } catch (e) {
        return null;
      }
    },

    async saveBranch({ commit, dispatch }, branchData) {
      commit('SET_ERROR', null);
      try {
        const isEdit = !!branchData.branch_id;
        let res;
        if (isEdit) {
          res = await window.melodi.api.put('/api/base/branches', branchData);
        } else {
          res = await window.melodi.api.post('/api/base/branches', branchData);
        }

        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Opération réussie');
          dispatch('fetchBranches');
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

    async deleteBranch({ commit, dispatch }, branchId) {
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.delete(`/api/base/branches?branch_id=${encodeURIComponent(branchId)}`);
        if (res && res.data && res.data.success) {
          commit('SET_SUCCESS_MESSAGE', res.data.message || 'Agence supprimée');
          dispatch('fetchBranches');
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

    async toggleBranchStatus({ commit, dispatch }, branchId) {
      try {
        const res = await window.melodi.api.post('/api/base/branches/toggle', { branch_id: branchId });
        if (res && res.data && res.data.success) {
          dispatch('fetchBranches');
          return true;
        }
        return false;
      } catch (e) {
        return false;
      }
    },
  },
});
