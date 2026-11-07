// @ts-nocheck
import { MelodiStore } from '/static/base/melodiJS/index.js';

export const store = new MelodiStore({
  state() {
    return {
      contacts: [],
      total: 0,
      page: 1,
      limit: 20,
      filters: {
        search: '',
        type: '',
        role: '',
        company_id: '',
      },
      currentContact: null,
      categories: [],
      companies: [],
      countries: [],
      addressTypes: [],
      channelTypes: [],
      loading: false,
      error: null,
      successMessage: null,
    };
  },

  getters: {
    isLoading(state) {
      return state.loading;
    },
    contactsList(state) {
      return state.contacts || [];
    },
    activeFilters(state) {
      return state.filters;
    },
    allCategories(state) {
      return state.categories || [];
    },
    currentContact(state) {
      return state.currentContact;
    },
  },

  mutations: {
    SET_LOADING(state, val) {
      state.loading = Boolean(val);
    },
    SET_ERROR(state, error) {
      state.error = error;
    },
    SET_SUCCESS_MESSAGE(state, msg) {
      state.successMessage = msg;
    },
    SET_CONTACTS(state, payload) {
      if (Array.isArray(payload)) {
        state.contacts = payload;
        state.total = payload.length;
      } else if (payload && typeof payload === 'object') {
        state.contacts = Array.isArray(payload.data) ? payload.data : [];
        state.total = payload.total !== undefined ? payload.total : state.contacts.length;
        state.page = payload.page || 1;
        state.limit = payload.limit || 20;
      } else {
        state.contacts = [];
        state.total = 0;
      }
    },
    SET_CURRENT_CONTACT(state, contact) {
      state.currentContact = contact;
    },
    SET_CATEGORIES(state, cats) {
      state.categories = Array.isArray(cats) ? cats : (cats && Array.isArray(cats.data) ? cats.data : []);
    },
    SET_COMPANIES(state, comps) {
      state.companies = comps || [];
    },
    SET_FORM_OPTIONS(state, payload) {
      if (payload) {
        state.categories = payload.categories || [];
        state.companies = payload.companies || [];
        state.countries = payload.countries || [];
        state.addressTypes = payload.address_types || [];
        state.channelTypes = payload.channel_types || [];
      }
    },
    UPDATE_FILTERS(state, partialFilters) {
      state.filters = Object.assign({}, state.filters, partialFilters);
      state.page = 1;
    },
    SET_PAGE(state, page) {
      state.page = page;
    },
  },

  actions: {
    async fetchCategories({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/contacts/categories');
        const list = Array.isArray(res) ? res : (res && res.data ? res.data : []);
        commit('SET_CATEGORIES', list);
      } catch (err) {
        console.error('Erreur chargement catégories:', err);
      }
    },

    async fetchFormOptions({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/contacts/options');
        if (res && res.success !== false) {
          const payload = res.data || res;
          commit('SET_FORM_OPTIONS', payload);
          return payload;
        }
      } catch (err) {
        console.error('Erreur chargement options formulaire contact:', err);
      }
      return null;
    },

    async fetchContacts({ commit, state }, customParams = {}) {
      commit('SET_LOADING', true);
      commit('SET_ERROR', null);
      try {
        const params = Object.assign(
          {
            page: state.page,
            limit: state.limit,
            search: state.filters.search,
            type: state.filters.type,
            role: state.filters.role,
            company_id: state.filters.company_id,
          },
          customParams
        );

        // Filter out empty keys
        const cleanParams = {};
        for (const k in params) {
          if (params[k] !== '' && params[k] !== null && params[k] !== undefined) {
            cleanParams[k] = params[k];
          }
        }

        const res = await window.melodi.api.get('/api/base/contacts', { params: cleanParams });
        if (res && res.success !== false) {
          commit('SET_CONTACTS', res);
        } else {
          commit('SET_ERROR', (res && res.error) || 'Erreur lors du chargement des contacts.');
        }
      } catch (err) {
        commit('SET_ERROR', err.message || 'Impossible de joindre le serveur.');
      } finally {
        commit('SET_LOADING', false);
      }
    },

    async fetchContactDetail({ commit }, contactId) {
      commit('SET_LOADING', true);
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.get('/api/base/contacts/detail', {
          params: { id: contactId },
        });
        if (res && res.success !== false) {
          const contact = (res && res.data) ? res.data : res;
          commit('SET_CURRENT_CONTACT', contact);
          return contact;
        } else {
          commit('SET_ERROR', (res && res.error) || 'Contact introuvable.');
          return null;
        }
      } catch (err) {
        commit('SET_ERROR', err.message || 'Erreur lors de la récupération du contact.');
        return null;
      } finally {
        commit('SET_LOADING', false);
      }
    },

    async saveContact({ commit, dispatch }, contactData) {
      commit('SET_LOADING', true);
      commit('SET_ERROR', null);
      try {
        let res;
        const isEdit = Boolean(contactData.contact_id);
        if (isEdit) {
          res = await window.melodi.api.put(
            `/api/base/contacts?id=${encodeURIComponent(contactData.contact_id)}`,
            contactData
          );
        } else {
          res = await window.melodi.api.post('/api/base/contacts', contactData);
        }
        if (res && res.success !== false) {
          commit('SET_SUCCESS_MESSAGE', (res && res.message) || 'Contact enregistré avec succès.');
          await dispatch('fetchContacts');
          return (res && res.data) ? res.data : res;
        } else {
          commit('SET_ERROR', (res && res.error) || 'Échec de sauvegarde.');
          return null;
        }
      } catch (err) {
        commit('SET_ERROR', err.message || 'Erreur lors de la sauvegarde.');
        return null;
      } finally {
        commit('SET_LOADING', false);
      }
    },

    async deleteContact({ commit, dispatch }, contactId) {
      commit('SET_LOADING', true);
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.delete(
          `/api/base/contacts?id=${encodeURIComponent(contactId)}`
        );
        if (res && res.success !== false) {
          commit('SET_SUCCESS_MESSAGE', (res && res.message) || 'Contact supprimé.');
          await dispatch('fetchContacts');
          return true;
        } else {
          commit('SET_ERROR', (res && res.error) || 'Impossible de supprimer ce contact.');
          return false;
        }
      } catch (err) {
        commit('SET_ERROR', err.message || 'Erreur lors de la suppression.');
        return false;
      } finally {
        commit('SET_LOADING', false);
      }
    },
  },
});
