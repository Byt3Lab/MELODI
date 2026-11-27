// @ts-nocheck

function drainEffects() {
  const root = document.getElementById('users-app');
  const app = root?.__melodijs_instance?.app;
  if (app && Array.isArray(app._mountedComponents)) {
    app._mountedComponents.forEach((comp) => {
      let max = 10;
      while (comp && comp._postMountEffects && comp._postMountEffects.length > 0 && max > 0) {
        const effects = comp._postMountEffects;
        comp._postMountEffects = [];
        effects.forEach((fn) => {
          try { fn(); } catch (e) { /* ignore */ }
        });
        max--;
      }
    });
  }
}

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

  watch: {
    users() {
      setTimeout(drainEffects, 0);
      setTimeout(drainEffects, 50);
    },
  },

  methods: {
    onSearch() {
      this.$store.commit('UPDATE_FILTERS', { search: this.searchQuery });
      this.$store.dispatch('fetchUsers').then(() => {
        setTimeout(drainEffects, 0);
      });
    },

    onFilterChange() {
      this.$store.commit('UPDATE_FILTERS', {
        role: this.selectedRole,
        status: this.selectedStatus,
      });
      this.$store.dispatch('fetchUsers').then(() => {
        setTimeout(drainEffects, 0);
      });
    },

    goToNew() {
      this.$router.push('/new');
    },

    goToDetail(id) {
      this.$router.push(`/detail/${encodeURIComponent(id)}`);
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
      setTimeout(drainEffects, 0);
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
          setTimeout(drainEffects, 0);
        }
      } finally {
        this.deleting = false;
      }
    },
  },

  mounted() {
    this.$store.dispatch('fetchMetadata');
    this.$store.dispatch('fetchUsers').then(() => {
      setTimeout(drainEffects, 0);
      setTimeout(drainEffects, 50);
    });
  },

  hooks: {
    mounted() {
      this.$store.dispatch('fetchMetadata');
      this.$store.dispatch('fetchUsers').then(() => {
        setTimeout(drainEffects, 0);
        setTimeout(drainEffects, 50);
      });
    },
  },

  template: { el: '#tpl-users-list' },
};
