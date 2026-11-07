// @ts-nocheck
export const RolesListView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      permissionSearch: '',
      roleForm: {
        role_id: null,
        name: '',
        slug: '',
        description: '',
        permission_ids: [],
      },
    };
  },

  computed: {
    roles() {
      return this.$store.state.roles || [];
    },
    permissions() {
      return this.$store.state.permissions || [];
    },
    permissionsByModule() {
      const q = (this.permissionSearch || '').toLowerCase().trim();
      const grouped = {};
      for (const p of this.permissions) {
        if (q && !p.code.toLowerCase().includes(q) && !(p.name || '').toLowerCase().includes(q)) {
          continue;
        }
        const mod = p.module || 'Autre';
        if (!grouped[mod]) grouped[mod] = [];
        grouped[mod].push(p);
      }
      return grouped;
    },
  },

  methods: {
    goBack() {
      this.$router.push('/list');
    },

    editRole(role) {
      this.roleForm = {
        role_id: role.role_id,
        name: role.name || '',
        slug: role.slug || '',
        description: role.description || '',
        permission_ids: role.permission_ids ? [...role.permission_ids] : [],
      };
    },

    resetRoleForm() {
      this.roleForm = {
        role_id: null,
        name: '',
        slug: '',
        description: '',
        permission_ids: [],
      };
    },

    toggleAllModule(moduleName, perms) {
      const allSelected = perms.every(p => this.roleForm.permission_ids.includes(p.permission_id));
      if (allSelected) {
        const toRemove = new Set(perms.map(p => p.permission_id));
        this.roleForm.permission_ids = this.roleForm.permission_ids.filter(id => !toRemove.has(id));
      } else {
        const currentSet = new Set(this.roleForm.permission_ids);
        for (const p of perms) {
          currentSet.add(p.permission_id);
        }
        this.roleForm.permission_ids = Array.from(currentSet);
      }
    },

    async saveRole() {
      const ok = await this.$store.dispatch('saveRole', this.roleForm);
      if (ok) {
        this.resetRoleForm();
      }
    },

    async deleteRole(id) {
      if (confirm('Voulez-vous supprimer ce rôle ?')) {
        await this.$store.dispatch('deleteRole', id);
      }
    },
  },

  mounted() {
    this.$store.dispatch('fetchMetadata');
  },

  template: { el: '#tpl-roles-list' },
};
