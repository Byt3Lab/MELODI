// @ts-nocheck
export const CurrenciesSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-currencies' },
  data() {
    return {
      activeTab: 'currencies',
      showCurrencyModal: false,
      currencyForm: { code: '', name: '', symbol: '' },
      showRateModal: false,
      rateForm: { from_currency: '', to_currency: '', rate: 1.0, save_inverse: true },
      settingDefault: false,
    };
  },
  computed: {
    currencies() {
      return this.$store.state.currencies || [];
    },
    defaultCurrency() {
      return this.$store.state.defaultCurrency || 'XAF';
    },
    rates() {
      return this.$store.state.rates || [];
    },
  },
  methods: {
    async makeDefault(curr) {
      if (this.settingDefault) return;
      this.settingDefault = true;
      try {
        await this.$store.dispatch('setDefaultCurrency', curr.code);
      } finally {
        this.settingDefault = false;
      }
    },
    async saveCurrency() {
      const ok = await this.$store.dispatch('saveCurrency', this.currencyForm);
      if (ok) {
        this.showCurrencyModal = false;
        this.currencyForm = { code: '', name: '', symbol: '' };
      }
    },
    async deleteCurrency(curr) {
      if (curr.code === this.defaultCurrency) {
        alert('Impossible de supprimer la devise par défaut du système.');
        return;
      }
      if (!confirm(`Supprimer la devise ${curr.code} ?`)) return;
      await this.$store.dispatch('deleteCurrency', curr.code);
    },
    async saveRate() {
      const ok = await this.$store.dispatch('saveRate', this.rateForm);
      if (ok) {
        this.showRateModal = false;
        this.rateForm = { from_currency: '', to_currency: '', rate: 1.0, save_inverse: true };
      }
    },
    async deleteRate(rate) {
      if (!confirm(`Supprimer le taux ${rate.from_currency} -> ${rate.to_currency} ?`)) return;
      await this.$store.dispatch('deleteRate', rate.from_currency, rate.to_currency);
    },
    refresh() {
      this.$store.dispatch('fetchCurrencies');
      this.$store.dispatch('fetchRates');
    },
  },
  mounted() {
    this.refresh();
  },
};
