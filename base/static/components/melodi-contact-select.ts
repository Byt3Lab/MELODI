// @ts-nocheck
/**
 * Composant Réutilisable MelodiJS : Sélecteur de Contact(s)
 * Conforme aux standards AGENTS.md §8.5 & §8.6.
 */
export const MelodiContactSelect = {
  name: 'MelodiContactSelect',
  delimiters: ['[[', ']]'],
  props: {
    modelValue: { type: String, default: '' },
    label: { type: String, default: 'Contact' },
    placeholder: { type: String, default: 'Rechercher un contact...' },
    disabled: { type: Boolean, default: false },
    filterCategory: { type: String, default: '' },
  },
  data() {
    return {
      query: '',
      contacts: [],
      selectedContact: null,
      isOpen: false,
      loading: false,
      searchTimeout: null,
    };
  },
  watch: {
    modelValue(val) {
      if (!val) {
        this.selectedContact = null;
      } else if (!this.selectedContact || this.selectedContact.id !== val) {
        this.fetchContactById(val);
      }
    },
  },
  methods: {
    async fetchContactById(id) {
      if (!id) return;
      try {
        const res = await window.melodi.api.get(`/api/base/contacts/${id}`);
        if (res && res.data && res.data.data) {
          this.selectedContact = res.data.data;
        }
      } catch (e) {
        console.warn('Erreur chargement contact', e);
      }
    },
    onSearchInput() {
      clearTimeout(this.searchTimeout);
      this.searchTimeout = setTimeout(() => {
        this.searchContacts();
      }, 300);
    },
    async searchContacts() {
      this.loading = true;
      try {
        let url = `/api/base/contacts?search=${encodeURIComponent(this.query)}&per_page=15`;
        if (this.filterCategory) {
          url += `&category=${encodeURIComponent(this.filterCategory)}`;
        }
        const res = await window.melodi.api.get(url);
        if (res && res.data && res.data.data) {
          this.contacts = res.data.data.items || res.data.data;
          this.isOpen = true;
        }
      } catch (e) {
        console.warn('Erreur recherche contact', e);
      } finally {
        this.loading = false;
      }
    },
    selectItem(contact) {
      this.selectedContact = contact;
      this.isOpen = false;
      this.$emit('update:modelValue', contact.id);
      this.$emit('change', contact);
    },
    clear() {
      this.selectedContact = null;
      this.$emit('update:modelValue', '');
      this.$emit('change', null);
    },
  },
  mounted() {
    if (this.modelValue) {
      this.fetchContactById(this.modelValue);
    }
  },
  template: `
    <div class="melodi-contact-select position-relative">
      <label v-if="label" class="form-label small text-muted mb-1">[[ label ]]</label>
      
      <div v-if="selectedContact" class="d-flex align-items-center justify-content-between p-2 border rounded ds-card bg-light">
        <div class="d-flex align-items-center gap-2">
          <div class="avatar-sm rounded-circle bg-primary text-white d-flex align-items-center justify-content-center" style="width: 28px; height: 28px; font-size: 12px;">
            [[ (selectedContact.display_name || selectedContact.name || 'C').charAt(0).toUpperCase() ]]
          </div>
          <div>
            <div class="fw-semibold small">[[ selectedContact.display_name || selectedContact.name ]]</div>
            <div class="text-muted" style="font-size: 11px;">[[ selectedContact.email || selectedContact.phone || selectedContact.id ]]</div>
          </div>
        </div>
        <button type="button" class="btn btn-sm text-danger p-0 border-0" @click="clear" :disabled="disabled">
          &times;
        </button>
      </div>

      <div v-else>
        <input
          type="text"
          class="form-control ds-input"
          :placeholder="placeholder"
          v-model="query"
          @input="onSearchInput"
          @focus="searchContacts"
          :disabled="disabled"
        />
        <div v-if="isOpen && contacts.length > 0" class="position-absolute w-100 shadow rounded ds-card bg-white mt-1 border" style="z-index: 1050; max-height: 220px; overflow-y: auto;">
          <div 
            v-for="c in contacts" 
            :key="c.id" 
            class="p-2 border-bottom cursor-pointer hover-bg-light d-flex align-items-center justify-content-between"
            style="cursor: pointer;"
            @click="selectItem(c)"
          >
            <div>
              <div class="fw-semibold small">[[ c.display_name || c.name ]]</div>
              <div class="text-muted" style="font-size: 11px;">[[ c.email || c.phone || '' ]]</div>
            </div>
            <span class="badge ds-badge bg-secondary" style="font-size: 10px;">[[ c.category || 'contact' ]]</span>
          </div>
        </div>
      </div>
    </div>
  `
};
