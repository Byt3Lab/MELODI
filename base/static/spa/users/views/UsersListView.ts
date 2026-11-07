// @ts-nocheck
export const UsersListView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      searchQuery: '',
      selectedRole: '',
      selectedStatus: '',
      userToDelete: null,
      showDeleteModal: false,
      deleting: false,
    };
  },

  computed: {
    users() {
      return this.$store.state.users || [];
    },
    roles() {
      return this.$store.state.roles || [];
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
      this.$store.dispatch('fetchUsers');
    },

    onFilterChange() {
      this.$store.commit('UPDATE_FILTERS', {
        role: this.selectedRole,
        status: this.selectedStatus,
      });
      this.$store.dispatch('fetchUsers');
    },

    goToNew() {
      this.$router.push('/new');
    },

    goToEdit(id) {
      this.$router.push(`/edit/${encodeURIComponent(id)}`);
    },

    goToRoles() {
      this.$router.push('/roles');
    },

    goToSessions() {
      this.$router.push('/sessions');
    },

    goToLogs() {
      this.$router.push('/logs');
    },

    async toggleUser(user) {
      await this.$store.dispatch('toggleUser', user.user_id);
    },

    confirmDelete(user) {
      this.userToDelete = user;
      this.showDeleteModal = true;
    },

    cancelDelete() {
      this.userToDelete = null;
      this.showDeleteModal = false;
    },

    async executeDelete() {
      if (!this.userToDelete) return;
      this.deleting = true;
      try {
        const ok = await this.$store.dispatch('deleteUser', this.userToDelete.user_id);
        if (ok) {
          this.cancelDelete();
        }
      } finally {
        this.deleting = false;
      }
    },
  },

  mounted() {
    this.$store.dispatch('fetchMetadata');
    this.$store.dispatch('fetchUsers');
  },

  hooks: {
    mounted() {
      this.$store.dispatch('fetchMetadata');
      this.$store.dispatch('fetchUsers');
    },
  },

  template: { el: '#tpl-users-list' },
};
