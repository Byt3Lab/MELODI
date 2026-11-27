// @ts-nocheck
export const UserDetailView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-user-detail' },
  data() {
    return {
      user: null,
      loading: true,
      error: null,
    };
  },

  computed: {
    userRoles() {
      if (!this.user || !this.user.role_ids || !this.$store.state.roles) return [];
      const roleIds = new Set(this.user.role_ids);
      return this.$store.state.roles.filter(r => roleIds.has(r.role_id));
    },
    displayName() {
      if (!this.user) return '';
      const fn = this.user.first_name || '';
      const ln = this.user.last_name || '';
      const full = `${fn} ${ln}`.trim();
      return full || this.user.display_name || this.user.username;
    },
    initial() {
      return (this.user?.username?.[0] || 'U').toUpperCase();
    },
  },

  methods: {
    goBack() {
      this.$router.push('/list');
    },

    goToEdit() {
      if (this.user?.user_id) {
        this.$router.push(`/edit/${encodeURIComponent(this.user.user_id)}`);
      }
    },

    getUserId() {
      if (this.$router) {
        const p = typeof this.$router.params === 'function' ? this.$router.params() : (this.$router.params || {});
        if (p && p.id) return p.id;
      }
      if (this.$route && this.$route.params && this.$route.params.id) {
        return this.$route.params.id;
      }
      const path = (this.$router && typeof this.$router.currentRoute === 'function')
        ? this.$router.currentRoute()
        : (window.location.hash || '');
      const match = path.match(/(?:#|\/)?(?:detail|view)\/([^/?#]+)/);
      if (match && match[1]) {
        return decodeURIComponent(match[1]);
      }
      return null;
    },

    async loadUser(id) {
      this.loading = true;
      this.error = null;
      try {
        const data = await this.$store.dispatch('fetchUserDetail', id);
        if (data) {
          this.user = data;
        } else {
          this.error = "Utilisateur introuvable";
        }
      } catch (e) {
        this.error = e.message || "Erreur de chargement";
      } finally {
        this.loading = false;
      }
    },

    async toggleStatus() {
      if (!this.user) return;
      await this.$store.dispatch('toggleUser', this.user.user_id);
      this.user.is_active = !this.user.is_active;
    },

    async init() {
      this.$store.dispatch('fetchMetadata');
      const userId = this.getUserId();
      if (userId) {
        await this.loadUser(userId);
      } else {
        this.error = "Identifiant utilisateur manquant";
        this.loading = false;
      }
    },
  },

  mounted() {
    this.init();
  },

  hooks: {
    mounted() {
      this.init();
    },
  },
};
