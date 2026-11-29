// @ts-nocheck
export const GeneralSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-general' },
  data() {
    return {
      saving: false,
      uploadingLogo: false,
      uploadingFavicon: false,
      timezones: [],
      form: {
        org_name: 'MELODI ERP',
        system_email: '',
        timezone: 'Africa/Douala',
        date_format: 'DD/MM/YYYY',
        maintenance_mode: false,
        org_logo_url: '/static/base/melodi.png',
        org_favicon_url: '/static/base/icon.png',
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
        this.applySettings(val);
      },
    },
  },
  methods: {
    applySettings(val) {
      if (!val || typeof val !== 'object') return;
      const maintRaw = val.maintenance_mode;
      const isMaint = maintRaw === true || maintRaw === 1 || String(maintRaw).trim().toLowerCase() === 'true' || String(maintRaw).trim() === '1';
      this.form = {
        ...this.form,
        org_name: val.org_name || val.app_name || 'MELODI ERP',
        system_email: val.system_email || val.org_email || '',
        timezone: val.timezone || 'Africa/Douala',
        date_format: val.date_format || 'DD/MM/YYYY',
        maintenance_mode: isMaint,
        org_logo_url: val.org_logo_url || val.org_logo_path || '/static/base/melodi.png',
        org_favicon_url: val.org_favicon_url || '/static/base/icon.png',
      };
    },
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
    async uploadLogo(event) {
      const file = event?.target?.files?.[0];
      if (!file) return;
      this.uploadingLogo = true;
      try {
        const fd = new FormData();
        fd.append('file', file);
        const res = await fetch('/api/base/settings/upload-logo', { method: 'POST', body: fd });
        const json = await res.json();
        if (json?.success && json?.data?.url) {
          this.form.org_logo_url = json.data.url + '?t=' + Date.now();
          this.$store.commit('SET_SUCCESS_MESSAGE', json.message || 'Logo mis à jour');
          await this.$store.dispatch('fetchSettings');
        } else {
          this.$store.commit('SET_ERROR', json?.error || 'Erreur lors du téléversement du logo');
        }
      } catch (e) {
        this.$store.commit('SET_ERROR', e.message || 'Erreur lors du téléversement du logo');
      } finally {
        this.uploadingLogo = false;
      }
    },
    async uploadFavicon(event) {
      const file = event?.target?.files?.[0];
      if (!file) return;
      this.uploadingFavicon = true;
      try {
        const fd = new FormData();
        fd.append('file', file);
        const res = await fetch('/api/base/settings/upload-favicon', { method: 'POST', body: fd });
        const json = await res.json();
        if (json?.success && json?.data?.url) {
          this.form.org_favicon_url = json.data.url + '?t=' + Date.now();
          this.$store.commit('SET_SUCCESS_MESSAGE', json.message || 'Favicon mis à jour');
          await this.$store.dispatch('fetchSettings');
        } else {
          this.$store.commit('SET_ERROR', json?.error || 'Erreur lors du téléversement du favicon');
        }
      } catch (e) {
        this.$store.commit('SET_ERROR', e.message || 'Erreur lors du téléversement du favicon');
      } finally {
        this.uploadingFavicon = false;
      }
    },
    async save() {
      this.saving = true;
      try {
        await this.$store.dispatch('saveSettings', {
          org_name: this.form.org_name,
          app_name: this.form.org_name,
          system_email: this.form.system_email,
          org_email: this.form.system_email,
          timezone: this.form.timezone,
          date_format: this.form.date_format,
          maintenance_mode: this.form.maintenance_mode,
        });
      } finally {
        this.saving = false;
      }
    },
  },
  async mounted() {
    if (this.$store.state.settings && Object.keys(this.$store.state.settings).length > 0) {
      this.applySettings(this.$store.state.settings);
    }
    const data = await this.$store.dispatch('fetchSettings');
    if (data) {
      this.applySettings(data);
    }
    this.$store.dispatch('fetchServices');
    this.loadGeoData();
  },
};
