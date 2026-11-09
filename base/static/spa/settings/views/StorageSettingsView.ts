// @ts-nocheck
export const StorageSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-storage' },
  data() {
    return {
      saving: false,
      form: {
        default_backend: 'local',
        local_path: './storage',
        s3_bucket: '',
        s3_endpoint: '',
        s3_region: 'us-east-1',
        s3_access_key: '',
        s3_secret_key: '',
        gcs_bucket: '',
        active_backends: ['local'],
      },
    };
  },
  computed: {
    storageSettings() {
      return this.$store.state.storageSettings || {};
    },
    allBackends() {
      return (this.$store.state.storageSettings && this.$store.state.storageSettings.all_backends) || [];
    },
  },
  watch: {
    storageSettings: {
      immediate: true,
      handler(val) {
        if (val) {
          this.form.default_backend = val.default_backend || 'local';
          this.form.local_path = val.local_path || './storage';
          this.form.s3_bucket = val.s3_bucket || '';
          this.form.s3_endpoint = val.s3_endpoint || '';
          this.form.s3_region = val.s3_region || 'us-east-1';
          this.form.s3_access_key = val.s3_access_key || '';
          this.form.gcs_bucket = val.gcs_bucket || '';
          if (Array.isArray(val.active_backends)) {
            this.form.active_backends = val.active_backends.map((b) => (typeof b === 'object' ? b.id : b));
          }
        }
      },
    },
  },
  methods: {
    isBackendActive(id) {
      return this.form.active_backends.includes(id);
    },
    toggleBackend(id) {
      if (id === this.form.default_backend) return;
      const idx = this.form.active_backends.indexOf(id);
      if (idx >= 0) {
        this.form.active_backends.splice(idx, 1);
      } else {
        this.form.active_backends.push(id);
      }
    },
    async save() {
      this.saving = true;
      try {
        await this.$store.dispatch('saveStorageSettings', this.form);
      } finally {
        this.saving = false;
      }
    },
  },
  mounted() {
    this.$store.dispatch('fetchStorageSettings');
  },
};
