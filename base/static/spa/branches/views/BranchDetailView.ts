// @ts-nocheck
export const BranchDetailView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      branch: null,
      loading: true,
      switching: false,
      selectedUserId: '',
      availableUsers: [],
      showAttachModal: false,
      attaching: false,
    };
  },

  methods: {
    goBack() {
      this.$router.push('/list');
    },

    goToEdit(id) {
      this.$router.push(`/edit/${id}`);
    },

    async loadBranch(id) {
      this.loading = true;
      try {
        const data = await this.$store.dispatch('fetchBranchDetail', id);
        this.branch = data;
      } finally {
        this.loading = false;
      }
    },

    async loadAvailableUsers() {
      try {
        const res = await window.melodi.api.get('/api/base/users?per_page=100');
        if (res && res.data && res.data.success) {
          this.availableUsers = res.data.data.items || res.data.data;
        }
      } catch (e) {
        console.warn('Erreur chargement utilisateurs', e);
      }
    },

    async switchActiveBranch() {
      if (!this.branch) return;
      this.switching = true;
      try {
        const res = await window.melodi.api.post('/api/base/branches/switch', { branch_id: this.branch.branch_id });
        if (res && res.data && res.data.success) {
          alert('Agence active modifiée avec succès.');
          window.location.reload();
        } else {
          alert((res && res.data && res.data.error) || 'Impossible de changer d\'agence');
        }
      } catch (e) {
        alert(e.message || 'Erreur réseau');
      } finally {
        this.switching = false;
      }
    },

    async detachUser(userId) {
      if (!confirm('Détacher cet utilisateur de cette succursale ?')) return;
      try {
        const res = await window.melodi.api.delete('/api/base/branches/users', {
          branch_id: this.branch.branch_id,
          user_id: userId,
        });
        if (res && res.data && res.data.success) {
          this.loadBranch(this.branch.branch_id);
        } else {
          alert((res && res.data && res.data.error) || 'Erreur détachement');
        }
      } catch (e) {
        alert(e.message || 'Erreur réseau');
      }
    },

    async attachUser() {
      if (!this.selectedUserId) return;
      this.attaching = true;
      try {
        const res = await window.melodi.api.post('/api/base/branches/users', {
          branch_id: this.branch.branch_id,
          user_id: this.selectedUserId,
        });
        if (res && res.data && res.data.success) {
          this.showAttachModal = false;
          this.selectedUserId = '';
          this.loadBranch(this.branch.branch_id);
        } else {
          alert((res && res.data && res.data.error) || 'Erreur affectation');
        }
      } catch (e) {
        alert(e.message || 'Erreur réseau');
      } finally {
        this.attaching = false;
      }
    },
  },

  mounted() {
    this.loadAvailableUsers();
    const params = this.$router.currentRoute ? this.$router.currentRoute.params : {};
    if (params && params.id) {
      this.loadBranch(params.id);
    }
  },

  template: { el: '#tpl-branch-detail' },
};
