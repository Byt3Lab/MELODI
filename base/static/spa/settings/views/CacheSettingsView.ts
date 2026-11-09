// @ts-nocheck
export const CacheSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-cache' },
  data() {
    return {
      saving: false,
      clearing: false,
      showPurgeModal: false,
      form: {
        cache_backend: 'memory',
        redis_host: '127.0.0.1',
        redis_port: 6379,
        redis_db: 0,
        redis_password: '',
      },
    };
  },
  computed: {
    stats() {
      return this.$store.state.cacheStats || {};
    },
    settings() {
      return this.$store.state.settings || {};
    },
  },
  watch: {
    settings: {
      immediate: true,
      handler(val) {
        if (val) {
          this.form.cache_backend = val.cache_backend || 'memory';
          this.form.redis_host = val.redis_host || '127.0.0.1';
          this.form.redis_port = parseInt(val.redis_port || 6379, 10);
          this.form.redis_db = parseInt(val.redis_db || 0, 10);
          this.form.redis_password = val.redis_password || '';
        }
      },
    },
  },
  methods: {
    async save() {
      this.saving = true;
      try {
        await this.$store.dispatch('saveSettings', this.form);
      } finally {
        this.saving = false;
      }
    },
    async confirmPurge() {
      this.clearing = true;
      try {
        await this.$store.dispatch('clearCache');
        this.showPurgeModal = false;
      } finally {
        this.clearing = false;
      }
    },
    refresh() {
      this.$store.dispatch('fetchCacheStats');
      this.$store.dispatch('fetchSettings');
    },
  },
  mounted() {
    this.refresh();
  },
};
