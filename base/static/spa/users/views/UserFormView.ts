// @ts-nocheck
import { MelodiContactSelect } from '/static/base/components/melodi-contact-select.js';

export const UserFormView = {
  delimiters: ['[[', ']]'],
  components: {
    MelodiContactSelect,
  },
  data() {
    return {
      form: {
        user_id: null,
        username: '',
        password: '',
        contact_id: '',
        first_name: '',
        last_name: '',
        email: '',
        phone: '',
        is_active: true,
        is_sudo: false,
        is_person: true,
        role_ids: [],
        branch_ids: [],
        default_branch_id: '',
      },
      saving: false,
    };
  },

  computed: {
    isEdit() {
      return !!this.form.user_id;
    },
    roles() {
      return this.$store.state.roles || [];
    },
    branches() {
      return this.$store.state.branches || [];
    },
  },

  methods: {
    goBack() {
      this.$router.push('/list');
    },

    onContactChange(contact) {
      if (contact) {
        if (!this.form.first_name && !this.form.last_name) {
          const parts = (contact.name || '').split(' ');
          this.form.first_name = parts[0] || '';
          this.form.last_name = parts.slice(1).join(' ') || '';
        }
        if (!this.form.email) this.form.email = contact.email || '';
        if (!this.form.phone) this.form.phone = contact.phone || '';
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
      const match = path.match(/(?:#|\/)?edit\/([^/?#]+)/);
      if (match && match[1]) {
        return decodeURIComponent(match[1]);
      }
      return null;
    },

    async loadUser(id) {
      const data = await this.$store.dispatch('fetchUserDetail', id);
      if (data) {
        const parts = (data.display_name && data.display_name !== data.username) ? data.display_name.split(' ') : [];
        this.form = {
          user_id: data.user_id,
          username: data.username || '',
          password: '',
          contact_id: data.contact_id || '',
          first_name: data.first_name || parts[0] || '',
          last_name: data.last_name || parts.slice(1).join(' ') || '',
          email: data.email || '',
          phone: data.phone || '',
          is_active: data.is_active !== false,
          is_sudo: !!data.is_sudo,
          is_person: data.is_person !== false,
          role_ids: data.role_ids || [],
          branch_ids: data.branch_ids || [],
          default_branch_id: data.default_branch_id || (data.branch_ids && data.branch_ids[0]) || '',
        };
      }
    },

    async saveUser() {
      this.saving = true;
      try {
        const ok = await this.$store.dispatch('saveUser', this.form);
        if (ok) {
          this.$router.push('/list');
        }
      } finally {
        this.saving = false;
      }
    },

    async init() {
      this.$store.dispatch('fetchMetadata');
      const userId = this.getUserId();
      if (userId) {
        await this.loadUser(userId);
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

  template: { el: '#tpl-user-form' },
};
