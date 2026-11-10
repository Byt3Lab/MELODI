// @ts-nocheck
import { MelodiMediaPicker } from '/static/base/components/melodi-media-picker.js';
import { MelodiBranchSelect } from '/static/base/components/melodi-branch-select.js';

export const OrgSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-org' },
  components: {
    'melodi-media-picker': MelodiMediaPicker,
    'melodi-branch-select': MelodiBranchSelect,
    MelodiMediaPicker,
    MelodiBranchSelect,
  },
  data() {
    return {
      loading: true,
      saving: false,
      countries: [],
      timezones: [],
      currencies: [],
      branches: [],
      logoPreview: '',
      faviconPreview: '',
      uploadingLogo: false,
      uploadingFavicon: false,
      form: {
        org_name: '',
        org_legal_name: '',
        org_email: '',
        org_phone: '',
        org_address: '',
        org_website: '',
        org_country: 'CM',
        org_currency: 'XAF',
        org_branch_id: '',
        org_tax_number: '',
        org_rccm: '',
        org_capital: '',
        timezone: 'Africa/Douala',
        date_format: 'DD/MM/YYYY',
        org_logo_url: '',
        org_logo_path: '',
        org_logo_id: '',
        org_favicon_url: '',
        org_favicon_id: '',
      },
    };
  },
  methods: {
    populateForm(data) {
      if (!data || typeof data !== 'object') return;
      for (const key of Object.keys(this.form)) {
        if (data[key] !== undefined && data[key] !== null) {
          this.form[key] = data[key];
        }
      }
      this.logoPreview = this.form.org_logo_url || this.form.org_logo_path || '/static/base/melodi.png';
      this.faviconPreview = this.form.org_favicon_url || '/static/base/icon.png';
    },

    async loadAll() {
      this.loading = true;
      try {
        // 1. Paramètres système
        const settings = await this.$store.dispatch('fetchSettings');
        if (settings) {
          this.populateForm(settings);
        } else if (this.$store.state.settings && Object.keys(this.$store.state.settings).length) {
          this.populateForm(this.$store.state.settings);
        }

        // 2. Référentiel géographique (Pays, Fuseaux)
        try {
          const geoRes = await window.melodi.api.get('/api/base/settings/geo-data');
          const geoData = (geoRes && geoRes.data && geoRes.data.data) ? geoRes.data.data : (geoRes && geoRes.data ? geoRes.data : geoRes);
          if (geoData) {
            if (Array.isArray(geoData.countries)) this.countries = geoData.countries;
            if (Array.isArray(geoData.timezones)) this.timezones = geoData.timezones;
            this.$store.commit('SET_GEO_DATA', geoData);
          }
        } catch (e) {
          console.warn('Erreur chargement geo-data', e);
        }

        // 3. Devises
        try {
          const curRes = await window.melodi.api.get('/api/base/settings/currencies');
          const curList = (curRes && curRes.data && Array.isArray(curRes.data.data))
            ? curRes.data.data
            : (curRes && Array.isArray(curRes.data) ? curRes.data : (curRes && Array.isArray(curRes) ? curRes : []));
          if (curList && curList.length) {
            this.currencies = curList;
          }
        } catch (e) {
          console.warn('Erreur chargement devises', e);
        }

        // 4. Succursales / Agences
        try {
          const brRes = await window.melodi.api.get('/api/base/branches?per_page=100');
          const brList = (brRes && brRes.data && (brRes.data.items || (Array.isArray(brRes.data) ? brRes.data : [])))
            || (brRes && (brRes.items || (Array.isArray(brRes) ? brRes : [])))
            || [];
          this.branches = brList;
        } catch (e) {
          console.warn('Erreur chargement branches', e);
        }
      } catch (err) {
        console.error('Erreur chargement organisation', err);
      } finally {
        this.loading = false;
      }
    },

    onBranchChange(event) {
      const selectedId = this.form.org_branch_id;
      if (!selectedId || !this.branches.length) return;
      const b = this.branches.find(item => (item.branch_id === selectedId || item.id === selectedId));
      if (!b) return;

      // Auto-compléter les champs s'ils sont encore vides ou par défaut
      if (!this.form.org_name || this.form.org_name === 'MELODI ERP') {
        this.form.org_name = b.name || '';
      }
      if (!this.form.org_email && b.email) {
        this.form.org_email = b.email;
      }
      if (!this.form.org_phone && b.phone) {
        this.form.org_phone = b.phone;
      }
      if (!this.form.org_address) {
        const addrParts = [b.street, b.city, b.state, b.zip_code].filter(Boolean);
        if (addrParts.length) this.form.org_address = addrParts.join(', ');
      }
      if (b.currency_code) {
        this.form.org_currency = b.currency_code;
      }
      if (b.timezone) {
        this.form.timezone = b.timezone;
      }
    },

    async onLogoSelected(event) {
      const file = event.target.files && event.target.files[0];
      if (!file) return;
      this.uploadingLogo = true;
      try {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('type', 'logo');
        const res = await window.melodi.api.post('/api/base/settings/upload-logo', formData, {
          headers: { 'Content-Type': 'multipart/form-data' }
        });
        const d = (res && res.data && res.data.data) ? res.data.data : (res && res.data ? res.data : res);
        if (d && d.url) {
          this.form.org_logo_url = d.url;
          this.form.org_logo_path = d.url;
          this.logoPreview = d.url;
          if (d.media_id) this.form.org_logo_id = d.media_id;
          this.$store.commit('SET_SUCCESS_MESSAGE', 'Logo téléversé avec succès !');
        }
      } catch (e) {
        this.$store.commit('SET_ERROR', 'Erreur lors du téléversement du logo : ' + (e.message || 'Erreur réseau'));
      } finally {
        this.uploadingLogo = false;
        event.target.value = '';
      }
    },

    async onFaviconSelected(event) {
      const file = event.target.files && event.target.files[0];
      if (!file) return;
      this.uploadingFavicon = true;
      try {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('type', 'favicon');
        const res = await window.melodi.api.post('/api/base/settings/upload-favicon', formData, {
          headers: { 'Content-Type': 'multipart/form-data' }
        });
        const d = (res && res.data && res.data.data) ? res.data.data : (res && res.data ? res.data : res);
        if (d && d.url) {
          this.form.org_favicon_url = d.url;
          this.faviconPreview = d.url;
          if (d.media_id) this.form.org_favicon_id = d.media_id;
          this.$store.commit('SET_SUCCESS_MESSAGE', 'Favicon / Icône téléversé avec succès !');
        }
      } catch (e) {
        this.$store.commit('SET_ERROR', 'Erreur lors du téléversement du favicon : ' + (e.message || 'Erreur réseau'));
      } finally {
        this.uploadingFavicon = false;
        event.target.value = '';
      }
    },

    removeLogo() {
      this.form.org_logo_url = '';
      this.form.org_logo_path = '';
      this.form.org_logo_id = '';
      this.logoPreview = '/static/base/melodi.png';
    },

    removeFavicon() {
      this.form.org_favicon_url = '';
      this.form.org_favicon_id = '';
      this.faviconPreview = '/static/base/icon.png';
    },

    async save() {
      this.saving = true;
      try {
        const ok = await this.$store.dispatch('saveSettings', this.form);
        if (ok) {
          this.$store.commit('SET_SUCCESS_MESSAGE', 'Paramètres de l\'organisation enregistrés avec succès !');
        }
      } finally {
        this.saving = false;
      }
    },
  },
  mounted() {
    this.loadAll();
  },
};
