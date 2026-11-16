// @ts-nocheck
export const GeneralSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-general' },
  data() {
    return {
      saving: false,
      timezones: [],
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
    async loadGeoData() {
      try {
        let res;
        if (window.melodi && window.melodi.api && typeof window.melodi.api.get === 'function') {
          res = await window.melodi.api.get('/api/base/settings/geo-data');
        } else {
          const resp = await fetch('/api/base/settings/geo-data');
          res = await resp.json();
        }
        const data = res?.data?.data || res?.data || res;
        const tz = data?.timezones;
        if (Array.isArray(tz) && tz.length > 0) {
          this.timezones = tz;
        }
      } catch (e) {
        console.warn('Erreur chargement fuseaux horaires:', e);
      }
    },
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
    this.loadGeoData();
  },
};
