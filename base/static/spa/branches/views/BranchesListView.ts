// @ts-nocheck
export const BranchesListView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      searchQuery: '',
      selectedType: '',
      selectedStatus: '',
      branchToDelete: null,
      showDeleteModal: false,
      deleting: false,
    };
  },

  computed: {
    branches() {
      return this.$store.state.branches || [];
    },
    types() {
      return this.$store.state.types || [];
    },
    orgBranchId() {
      return this.$store.state.orgBranchId;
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
      this.$store.dispatch('fetchBranches');
    },

    onFilterChange() {
      this.$store.commit('UPDATE_FILTERS', {
        type: this.selectedType,
        status: this.selectedStatus,
      });
      this.$store.dispatch('fetchBranches');
    },

    goToNew() {
      this.$router.push('/new');
    },

    goToEdit(id) {
      this.$router.push(`/edit/${encodeURIComponent(id)}`);
    },

    goToView(id) {
      this.$router.push(`/view/${encodeURIComponent(id)}`);
    },

    goToGeo() {
      this.$router.push('/geo');
    },

    async toggleActive(branch) {
      await this.$store.dispatch('toggleBranchStatus', branch.branch_id);
    },

    confirmDelete(branch) {
      this.branchToDelete = branch;
      this.showDeleteModal = true;
    },

    cancelDelete() {
      this.branchToDelete = null;
      this.showDeleteModal = false;
    },

    async executeDelete() {
      if (!this.branchToDelete) return;
      this.deleting = true;
      try {
        const ok = await this.$store.dispatch('deleteBranch', this.branchToDelete.branch_id);
        if (ok) {
          this.cancelDelete();
        }
      } finally {
        this.deleting = false;
      }
    },
  },

  mounted() {
    this.$store.dispatch('fetchTypes');
    this.$store.dispatch('fetchBranches');
  },

  hooks: {
    mounted() {
      this.$store.dispatch('fetchTypes');
      this.$store.dispatch('fetchBranches');
    },
  },

  template: { el: '#tpl-branches-list' },
};
