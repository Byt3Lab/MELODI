// @ts-nocheck
export const TaxesSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-taxes' },
  data() {
    return {
      activeTab: 'zones',
      showZoneModal: false,
      zoneForm: {
        tax_zone_id: null,
        name: '',
        code: '',
        country_code: 'CMR',
        invoice_immutable_on_validation: false,
        cash_rounding: false,
        is_active: true,
      },
      showTaxModal: false,
      taxForm: {
        tax_id: null,
        name: '',
        code: '',
        rate: 19.25,
        tax_type: 'percent',
        is_included_in_price: false,
        is_active: true,
      },
      showRuleModal: false,
      ruleForm: {
        tax_rule_id: null,
        tax_zone_id: '',
        tax_id: '',
        priority: 0,
        is_active: true,
      },
    };
  },
  computed: {
    taxesData() {
      return this.$store.state.taxesData || { zones: [], taxes: [], rules: [], countries: [] };
    },
    zones() {
      return this.taxesData.zones || [];
    },
    taxes() {
      return this.taxesData.taxes || [];
    },
    rules() {
      return this.taxesData.rules || [];
    },
  },
  methods: {
    openNewZoneModal() {
      this.zoneForm = {
        tax_zone_id: null,
        name: '',
        code: '',
        country_code: 'CMR',
        invoice_immutable_on_validation: false,
        cash_rounding: false,
        is_active: true,
      };
      this.showZoneModal = true;
    },
    async saveZone() {
      const ok = await this.$store.dispatch('saveTaxZone', this.zoneForm);
      if (ok) this.showZoneModal = false;
    },
    async deleteZone(z) {
      if (!confirm(`Supprimer la zone fiscale "${z.name}" ?`)) return;
      await this.$store.dispatch('deleteTaxZone', z.tax_zone_id);
    },
    openNewTaxModal() {
      this.taxForm = {
        tax_id: null,
        name: '',
        code: '',
        rate: 19.25,
        tax_type: 'percent',
        is_included_in_price: false,
        is_active: true,
      };
      this.showTaxModal = true;
    },
    async saveTax() {
      const ok = await this.$store.dispatch('saveTax', this.taxForm);
      if (ok) this.showTaxModal = false;
    },
    async deleteTax(t) {
      if (!confirm(`Supprimer la taxe "${t.name}" ?`)) return;
      await this.$store.dispatch('deleteTax', t.tax_id);
    },
    openNewRuleModal() {
      this.ruleForm = {
        tax_rule_id: null,
        tax_zone_id: this.zones.length ? this.zones[0].tax_zone_id : '',
        tax_id: this.taxes.length ? this.taxes[0].tax_id : '',
        priority: 0,
        is_active: true,
      };
      this.showRuleModal = true;
    },
    async saveRule() {
      const ok = await this.$store.dispatch('saveTaxRule', this.ruleForm);
      if (ok) this.showRuleModal = false;
    },
    async deleteRule(r) {
      if (!confirm(`Supprimer cette règle fiscale ?`)) return;
      await this.$store.dispatch('deleteTaxRule', r.tax_rule_id);
    },
    refresh() {
      this.$store.dispatch('fetchTaxes');
    },
  },
  mounted() {
    this.refresh();
  },
};
