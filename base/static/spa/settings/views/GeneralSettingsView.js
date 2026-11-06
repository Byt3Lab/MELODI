import { MelodiMediaPicker } from '/static/base/components/melodi-media-picker.js';
import { MelodiBranchSelect } from '/static/base/components/melodi-branch-select.js';

export const GeneralSettingsView = {
  delimiters: ['[[', ']]'],
  components: {
    MelodiMediaPicker,
    MelodiBranchSelect,
  },
  data() {
    return {
      currentSection: 'general',
      form: {
        org_name: '',
        org_email: '',
        org_phone: '',
        org_address: '',
        org_currency: 'XAF',
        org_branch_id: '',
        org_logo_id: '',
        org_favicon_id: '',
        timezone: 'Africa/Douala',
        date_format: 'DD/MM/YYYY',
        storage_backend: 'local',
        cache_backend: 'memory',
        tasks_backend: 'internal',
        email_backend: 'smtp',
        smtp_host: '',
        smtp_port: 587,
        smtp_user: '',
        smtp_password: '',
      },
      saving: false,
      clearingCache: false,
      testingEmail: false,
      testEmailTarget: '',
      // Devises
      currenciesList: [],
      showCurrencyModal: false,
      currencyForm: { code: '', name: '', symbol: '' },
      // Taxes
      taxesData: { zones: [], taxes: [], rules: [], countries: [] },
      taxTab: 'zones',
      showZoneModal: false,
      zoneForm: { tax_zone_id: null, name: '', code: '', country_code: 'CMR', invoice_immutable_on_validation: false, cash_rounding: false, is_active: true },
      showTaxModal: false,
      taxForm: { tax_id: null, name: '', code: '', rate: 19.25, tax_type: 'percent', is_included_in_price: false, is_active: true },
      showRuleModal: false,
      ruleForm: { tax_rule_id: null, tax_zone_id: '', tax_id: '', priority: 0, is_active: true },
    };
  },

  computed: {
    services() {
      return this.$store.state.services || [];
    },
  },

  methods: {
    setSection(sec) {
      this.currentSection = sec;
      if (sec === 'currencies') this.loadCurrencies();
      if (sec === 'taxes') this.loadTaxes();
    },

    async loadSettings() {
      await this.$store.dispatch('fetchSettings');
      const loaded = this.$store.state.settings || {};
      for (const k of Object.keys(this.form)) {
        if (loaded[k] !== undefined) {
          this.form[k] = loaded[k];
        }
      }
    },

    async saveSettings() {
      this.saving = true;
      try {
        await this.$store.dispatch('saveSettings', this.form);
      } finally {
        this.saving = false;
      }
    },

    async clearCache() {
      this.clearingCache = true;
      try {
        const res = await window.melodi.api.post('/api/base/settings/cache/clear');
        if (res && res.data && res.data.success) {
          alert('Cache système purgé avec succès !');
        } else {
          alert((res && res.data && res.data.error) || 'Erreur purge cache');
        }
      } catch (e) {
        alert(e.message || 'Erreur réseau');
      } finally {
        this.clearingCache = false;
      }
    },

    async testEmail() {
      if (!this.testEmailTarget) {
        alert('Veuillez saisir une adresse email destinataire.');
        return;
      }
      this.testingEmail = true;
      try {
        const res = await window.melodi.api.post('/api/base/settings/email/test', { email: this.testEmailTarget });
        if (res && res.data && res.data.success) {
          alert(res.data.message || 'Email de test envoyé avec succès !');
        } else {
          alert((res && res.data && res.data.error) || 'Échec de l\'envoi');
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      } finally {
        this.testingEmail = false;
      }
    },

    async loadCurrencies() {
      try {
        const res = await window.melodi.api.get('/api/base/settings/currencies');
        if (res && res.data && res.data.success) {
          this.currenciesList = res.data.data || [];
        }
      } catch (e) {
        console.warn('Erreur chargement devises', e);
      }
    },

    async saveCurrency() {
      try {
        const res = await window.melodi.api.post('/api/base/settings/currencies', this.currencyForm);
        if (res && res.data && res.data.success) {
          this.showCurrencyModal = false;
          this.currencyForm = { code: '', name: '', symbol: '' };
          this.loadCurrencies();
        } else {
          alert((res && res.data && res.data.error) || 'Erreur devise');
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      }
    },

    async deleteCurrency(code) {
      if (!confirm(`Supprimer la devise ${code} ?`)) return;
      try {
        const res = await window.melodi.api.delete(`/api/base/settings/currencies?code=${code}`);
        if (res && res.data && res.data.success) {
          this.loadCurrencies();
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      }
    },

    async loadTaxes() {
      try {
        const res = await window.melodi.api.get('/api/base/settings/taxes');
        if (res && res.data && res.data.success && res.data.data) {
          this.taxesData = res.data.data;
        }
      } catch (e) {
        console.warn('Erreur chargement taxes', e);
      }
    },

    async saveTaxZone() {
      try {
        const res = await window.melodi.api.post('/api/base/settings/tax-zones', this.zoneForm);
        if (res && res.data && res.data.success) {
          this.showZoneModal = false;
          this.loadTaxes();
        } else {
          alert((res && res.data && res.data.error) || 'Erreur zone');
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      }
    },

    async deleteTaxZone(id) {
      if (!confirm('Supprimer cette zone fiscale ?')) return;
      try {
        const res = await window.melodi.api.delete(`/api/base/settings/tax-zones?tax_zone_id=${id}`);
        if (res && res.data && res.data.success) {
          this.loadTaxes();
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      }
    },

    async saveTax() {
      try {
        const res = await window.melodi.api.post('/api/base/settings/taxes', this.taxForm);
        if (res && res.data && res.data.success) {
          this.showTaxModal = false;
          this.loadTaxes();
        } else {
          alert((res && res.data && res.data.error) || 'Erreur taxe');
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      }
    },

    async deleteTax(id) {
      if (!confirm('Supprimer cette taxe ?')) return;
      try {
        const res = await window.melodi.api.delete(`/api/base/settings/taxes?tax_id=${id}`);
        if (res && res.data && res.data.success) {
          this.loadTaxes();
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      }
    },

    async saveTaxRule() {
      try {
        const res = await window.melodi.api.post('/api/base/settings/tax-rules', this.ruleForm);
        if (res && res.data && res.data.success) {
          this.showRuleModal = false;
          this.loadTaxes();
        } else {
          alert((res && res.data && res.data.error) || 'Erreur règle');
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      }
    },

    async deleteTaxRule(id) {
      if (!confirm('Supprimer cette règle fiscale ?')) return;
      try {
        const res = await window.melodi.api.delete(`/api/base/settings/tax-rules?tax_rule_id=${id}`);
        if (res && res.data && res.data.success) {
          this.loadTaxes();
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      }
    },
  },

  mounted() {
    this.loadSettings();
    this.$store.dispatch('fetchServices');
  },

  template: { el: '#tpl-settings-general' },
};
