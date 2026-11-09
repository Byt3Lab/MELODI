// @ts-nocheck
import { MelodiMediaPicker } from '/static/base/components/melodi-media-picker.js';
import { MelodiBranchSelect } from '/static/base/components/melodi-branch-select.js';

export const OrgSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-org' },
  components: {
    MelodiMediaPicker,
    MelodiBranchSelect,
  },
  data() {
    return {
      saving: false,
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
        org_logo_id: '',
        org_favicon_id: '',
      },
    };
  },
  computed: {
    settings() {
      return this.$store.state.settings || {};
    },
    countries() {
      return this.$store.state.geoData.countries || [];
    },
    timezones() {
      return this.$store.state.geoData.timezones || [];
    },
    currencies() {
      return this.$store.state.currencies || [];
    },
  },
  watch: {
    settings: {
      immediate: true,
      handler(val) {
        if (val) {
          for (const key of Object.keys(this.form)) {
            if (val[key] !== undefined) {
              this.form[key] = val[key];
            }
          }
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
    this.$store.dispatch('fetchGeoData');
    this.$store.dispatch('fetchCurrencies');
  },
};
