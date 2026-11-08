// @ts-nocheck
export const ContactsListView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      searchQuery: '',
      selectedType: '',
      selectedRole: '',
      viewMode: 'table',
      contactToDelete: null,
      showDeleteModal: false,
    };
  },

  computed: {
    contacts() {
      return this.$store.state.contacts || [];
    },
    personsCount() {
      return (this.$store.state.contacts || []).filter((c) => c.is_person).length;
    },
    companiesCount() {
      return (this.$store.state.contacts || []).filter((c) => !c.is_person).length;
    },
    total() {
      return this.$store.state.total || 0;
    },
    page() {
      return this.$store.state.page || 1;
    },
    limit() {
      return this.$store.state.limit || 20;
    },
    totalPages() {
      return Math.ceil(this.total / this.limit) || 1;
    },
    categories() {
      return this.$store.state.categories || [];
    },
    loading() {
      return this.$store.state.loading;
    },
    error() {
      return this.$store.state.error;
    },
    successMessage() {
      return this.$store.state.successMessage;
    },
  },

  methods: {
    onSearch() {
      this.$store.commit('UPDATE_FILTERS', { search: this.searchQuery });
      this.$store.dispatch('fetchContacts');
    },

    filterByType(type) {
      this.selectedType = type;
      this.$store.commit('UPDATE_FILTERS', { type: type });
      this.$store.dispatch('fetchContacts');
    },

    setViewMode(mode) {
      this.viewMode = mode;
    },

    filterByRole(roleSlug) {
      this.selectedRole = this.selectedRole === roleSlug ? '' : roleSlug;
      this.$store.commit('UPDATE_FILTERS', { role: this.selectedRole });
      this.$store.dispatch('fetchContacts');
    },

    goToPage(p) {
      if (p < 1 || p > this.totalPages) return;
      this.$store.commit('SET_PAGE', p);
      this.$store.dispatch('fetchContacts');
    },

    goToNew() {
      this.$router.push('/new');
    },

    goToView(id) {
      this.$router.push(`/view/${encodeURIComponent(id)}`);
    },

    goToEdit(id) {
      this.$router.push(`/edit/${encodeURIComponent(id)}`);
    },

    confirmDelete(contact) {
      this.contactToDelete = contact;
      this.showDeleteModal = true;
    },

    cancelDelete() {
      this.contactToDelete = null;
      this.showDeleteModal = false;
    },

    async executeDelete() {
      if (!this.contactToDelete) return;
      const id = this.contactToDelete.contact_id;
      const success = await this.$store.dispatch('deleteContact', id);
      if (success) {
        this.cancelDelete();
      }
    },
  },

  mounted() {
    this.$store.dispatch('fetchCategories');
    this.$store.dispatch('fetchContacts');
  },

  hooks: {
    mounted() {
      this.$store.dispatch('fetchCategories');
      this.$store.dispatch('fetchContacts');
    },
  },

  template: { el: '#tpl-contacts-list' },
};
