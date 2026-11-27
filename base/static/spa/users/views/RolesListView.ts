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

  watch: {
    permissions() {
      setTimeout(drainEffects, 0);
      setTimeout(drainEffects, 50);
    },
    roles() {
      setTimeout(drainEffects, 0);
      setTimeout(drainEffects, 50);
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
      setTimeout(drainEffects, 0);
    },

    resetRoleForm() {
      this.roleForm = {
        role_id: null,
        name: '',
        slug: '',
        description: '',
        permission_ids: [],
      };
      setTimeout(drainEffects, 0);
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
      setTimeout(drainEffects, 0);
    },

    async saveRole() {
      const ok = await this.$store.dispatch('saveRole', this.roleForm);
      if (ok) {
        this.resetRoleForm();
        setTimeout(drainEffects, 0);
        setTimeout(drainEffects, 50);
      }
    },

    async deleteRole(id) {
      if (confirm('Voulez-vous supprimer ce rôle ?')) {
        await this.$store.dispatch('deleteRole', id);
        setTimeout(drainEffects, 0);
        setTimeout(drainEffects, 50);
      }
    },
  },

  mounted() {
    this.$store.dispatch('fetchMetadata').then(() => {
      setTimeout(drainEffects, 0);
      setTimeout(drainEffects, 50);
      setTimeout(drainEffects, 150);
    });
  },

  hooks: {
    mounted() {
      this.$store.dispatch('fetchMetadata').then(() => {
        setTimeout(drainEffects, 0);
        setTimeout(drainEffects, 50);
        setTimeout(drainEffects, 150);
      });
    },
  },

  template: { el: '#tpl-roles-list' },
};
