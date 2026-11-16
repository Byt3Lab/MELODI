// @ts-nocheck
export const UserFormView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      localLanguages: [],
      localTimezones: [],
      form: {
        user_id: null,
        username: '',
        password: '',
        first_name: '',
        last_name: '',
        email: '',
        phone: '',
        language_code: 'fr',
        timezone: 'Africa/Douala',
        is_active: true,
        is_sudo: false,
        is_person: true,
        role_ids: [],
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
    languages() {
      const s = this.$store.state.languages;
      if (Array.isArray(s) && s.length > 0) return s;
      return this.localLanguages || [];
    },
    timezones() {
      const s = this.$store.state.timezones;
      if (Array.isArray(s) && s.length > 0) return s;
      return this.localTimezones || [];
    },
  },

  methods: {
    goBack() {
      this.$router.push('/list');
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
        this.form = {
          user_id: data.user_id,
          username: data.username || '',
          password: '',
          first_name: data.first_name || '',
          last_name: data.last_name || '',
          email: data.email || '',
          phone: data.phone || '',
          language_code: data.language_code || 'fr',
          timezone: data.timezone || 'Africa/Douala',
          is_active: data.is_active !== false,
          is_sudo: !!data.is_sudo,
          is_person: data.is_person !== false,
          role_ids: data.role_ids || [],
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

      // Chargement direct depuis les APIs de base
      try {
        const lRes = await window.melodi.api.get('/api/base/languages');
        const lList = (lRes && lRes.data && lRes.data.languages)
          ? lRes.data.languages
          : ((lRes && lRes.languages) ? lRes.languages : []);
        if (lList && lList.length) {
          this.localLanguages = lList;
        }
      } catch (e) {
        console.warn('Erreur chargement langues autorisées', e);
      }

      try {
        const gRes = await window.melodi.api.get('/api/base/settings/geo-data');
        const gData = (gRes && gRes.data && gRes.data.data) ? gRes.data.data : (gRes && gRes.data ? gRes.data : gRes);
        if (gData && Array.isArray(gData.timezones) && gData.timezones.length) {
          this.localTimezones = gData.timezones;
        }
      } catch (e) {
        console.warn('Erreur chargement fuseaux horaires', e);
      }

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
