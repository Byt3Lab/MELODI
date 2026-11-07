// @ts-nocheck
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
        // S3 Storage
        s3_bucket: '',
        s3_region: 'eu-west-1',
        s3_endpoint: '',
        s3_access_key: '',
        s3_secret_key: '',
        s3_prefix: '',
        s3_use_ssl: true,
        // GCS Storage
        gcs_project_id: '',
        gcs_bucket: '',
        // Redis Cache
        redis_host: '127.0.0.1',
        redis_port: 6379,
        redis_db: 0,
        redis_password: '',
        // Celery & Taskiq
        celery_broker_url: 'redis://127.0.0.1:6379/1',
        celery_result_backend: 'redis://127.0.0.1:6379/2',
        taskiq_broker_url: 'redis://127.0.0.1:6379/3',
        // SES & Postfix Email
        ses_region: 'eu-west-1',
        ses_access_key: '',
        ses_secret_key: '',
        postfix_sendmail_path: '/usr/sbin/sendmail',
        // Process & WS
        process_manager: 'native',
        websocket_backend: 'native',
        websocket_port: 3001,
        websocket_ssl: false,
        num_workers: 1,
      },
      saving: false,
      clearingCache: false,
      testingEmail: false,
      testEmailTarget: '',
      // Devises & Taux
      currenciesList: [],
      ratesList: [],
      showCurrencyModal: false,
      currencyForm: { code: '', name: '', symbol: '' },
      showRateModal: false,
      rateForm: { from_currency: '', to_currency: '', rate: 1.0, save_inverse: true },
      // Taxes
      taxesData: { zones: [], taxes: [], rules: [], countries: [] },
      taxTab: 'zones',
      showZoneModal: false,
      zoneForm: { tax_zone_id: null, name: '', code: '', country_code: 'CMR', invoice_immutable_on_validation: false, cash_rounding: false, is_active: true },
      showTaxModal: false,
      taxForm: { tax_id: null, name: '', code: '', rate: 19.25, tax_type: 'percent', is_included_in_price: false, is_active: true },
      showRuleModal: false,
      ruleForm: { tax_rule_id: null, tax_zone_id: '', tax_id: '', priority: 0, is_active: true },
      // Métriques, Licence, PM, WS
      serverMetrics: null,
      licenseInfo: null,
      licenseKeyInput: '',
      activatingLicense: false,
      syncingHub: false,
      pmStatus: null,
      reloadingPm: false,
      wsStatus: null,
      pingingWs: false,
      wsPingResult: null,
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
      if (window.location.hash !== `#/${sec}`) {
        window.location.hash = `#/${sec}`;
      }
      if (sec === 'currencies') {
        this.loadCurrencies();
        this.loadRates();
      }
      if (sec === 'taxes') this.loadTaxes();
      if (sec === 'server') this.loadServerMetrics();
      if (sec === 'hub') this.loadLicense();
      if (sec === 'process-manager') this.loadProcessManager();
      if (sec === 'websocket') this.loadWebSocket();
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

    // ─── Taux de change ───────────────────────────────────────────────
    async loadRates() {
      try {
        const res = await window.melodi.api.get('/api/base/settings/currencies/rates');
        if (res && res.data && res.data.success) {
          this.ratesList = res.data.data || [];
        }
      } catch (e) {
        console.warn('Erreur chargement taux', e);
      }
    },

    async saveRate() {
      try {
        const res = await window.melodi.api.post('/api/base/settings/currencies/rates', this.rateForm);
        if (res && res.data && res.data.success) {
          this.showRateModal = false;
          this.rateForm = { from_currency: '', to_currency: '', rate: 1.0, save_inverse: true };
          this.loadRates();
        } else {
          alert((res && res.data && res.data.error) || 'Erreur enregistrement taux');
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      }
    },

    async deleteRate(fromCur, toCur) {
      if (!confirm(`Supprimer le taux ${fromCur} -> ${toCur} ?`)) return;
      try {
        const res = await window.melodi.api.delete(`/api/base/settings/currencies/rates?from_currency=${fromCur}&to_currency=${toCur}`);
        if (res && res.data && res.data.success) {
          this.loadRates();
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      }
    },

    // ─── Serveur & Métriques ──────────────────────────────────────────
    async loadServerMetrics() {
      try {
        const res = await window.melodi.api.get('/api/base/settings/server-metrics');
        if (res && res.data && res.data.success) {
          this.serverMetrics = res.data.data;
        }
      } catch (e) {
        console.warn('Erreur métriques', e);
      }
    },

    // ─── Melodi Hub & Licence ─────────────────────────────────────────
    async loadLicense() {
      try {
        const res = await window.melodi.api.get('/api/base/settings/license');
        if (res && res.data && res.data.success) {
          this.licenseInfo = res.data.data;
        }
      } catch (e) {
        console.warn('Erreur licence', e);
      }
    },

    async activateLicense() {
      if (!this.licenseKeyInput) return;
      this.activatingLicense = true;
      try {
        const res = await window.melodi.api.post('/api/base/settings/license/activate', { license_key: this.licenseKeyInput });
        if (res && res.data && res.data.success) {
          alert('Licence activée avec succès !');
          this.licenseKeyInput = '';
          this.loadLicense();
        } else {
          alert((res && res.data && res.data.error) || 'Échec activation');
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      } finally {
        this.activatingLicense = false;
      }
    },

    async syncHub() {
      this.syncingHub = true;
      try {
        const res = await window.melodi.api.post('/api/base/settings/hub/sync');
        if (res && res.data && res.data.success) {
          alert(res.data.message || 'Synchronisation terminée avec succès.');
          this.loadLicense();
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      } finally {
        this.syncingHub = false;
      }
    },

    // ─── Process Manager ──────────────────────────────────────────────
    async loadProcessManager() {
      try {
        const res = await window.melodi.api.get('/api/base/settings/process-manager');
        if (res && res.data && res.data.success) {
          this.pmStatus = res.data.data;
        }
      } catch (e) {
        console.warn('Erreur PM', e);
      }
    },

    async reloadProcessManager() {
      this.reloadingPm = true;
      try {
        const res = await window.melodi.api.post('/api/base/settings/process-manager/reload');
        if (res && res.data && res.data.success) {
          alert('Superviseur rechargé avec succès.');
          this.loadProcessManager();
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      } finally {
        this.reloadingPm = false;
      }
    },

    // ─── WebSocket ────────────────────────────────────────────────────
    async loadWebSocket() {
      try {
        const res = await window.melodi.api.get('/api/base/settings/websocket/status');
        if (res && res.data && res.data.success) {
          this.wsStatus = res.data.data;
        }
      } catch (e) {
        console.warn('Erreur WS', e);
      }
    },

    async testWebSocketPing() {
      this.pingingWs = true;
      this.wsPingResult = null;
      try {
        const res = await window.melodi.api.post('/api/base/settings/websocket/test-ping');
        if (res && res.data && res.data.success) {
          this.wsPingResult = res.data.data;
        }
      } catch (e) {
        alert(e.message || 'Erreur WS Ping');
      } finally {
        this.pingingWs = false;
      }
    },
  },

  mounted() {
    this.loadSettings();
    this.$store.dispatch('fetchServices');
    const syncHash = () => {
      const hash = window.location.hash.replace(/^#\/?/, '');
      const validSections = [
        'general', 'services', 'storage', 'cache', 'tasks',
        'email', 'currencies', 'taxes', 'server', 'hub',
        'websocket', 'process-manager'
      ];
      if (hash && validSections.includes(hash)) {
        this.setSection(hash);
      }
    };
    syncHash();
    window.addEventListener('hashchange', syncHash);
  },

  template: { el: '#tpl-settings-general' },
};
