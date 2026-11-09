// @ts-nocheck
export const GeneralSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-general' },
  data() {
    return {
      saving: false,
      form: {
        app_name: 'MELODI ERP',
        timezone: 'Africa/Douala',
        date_format: 'DD/MM/YYYY',
        debug_mode: false,
        maintenance_mode: false,
      },
    };
  },
  computed: {
    services() {
      return this.$store.state.services || [];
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
          this.form.app_name = val.app_name || val.org_name || 'MELODI ERP';
          this.form.timezone = val.timezone || 'Africa/Douala';
          this.form.date_format = val.date_format || 'DD/MM/YYYY';
          this.form.debug_mode = val.debug_mode === 'true' || val.debug_mode === true;
          this.form.maintenance_mode = val.maintenance_mode === 'true' || val.maintenance_mode === true;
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
  },
  mounted() {
    this.$store.dispatch('fetchSettings');
    this.$store.dispatch('fetchServices');
  },
};
