// @ts-nocheck
export const ServicesSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-services' },
  data() {
    return {
      activeTab: 'server',
      savingWorkers: false,
      workersForm: {
        num_workers: 1,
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
    serverMetrics() {
      return this.$store.state.serverMetrics;
    },
    cpuCount() {
      return (this.serverMetrics && this.serverMetrics.cpu_count) || 1;
    },
    ramTotalGb() {
      return (this.serverMetrics && this.serverMetrics.ram_total_gb) || 2.0;
    },
    ramAvailableGb() {
      return (this.serverMetrics && this.serverMetrics.ram_available_gb) || 1.0;
    },
    recommendedWorkers() {
      return (this.serverMetrics && this.serverMetrics.recommended_workers) || Math.max(1, this.cpuCount);
    },
  },
  watch: {
    settings: {
      immediate: true,
      handler(val) {
        if (val) {
          const w = parseInt(val.num_workers, 10);
          this.workersForm.num_workers = isNaN(w) ? 1 : Math.max(1, Math.min(64, w));
        }
      },
    },
    serverMetrics: {
      immediate: true,
      handler(val) {
        if (val && val.current_workers) {
          this.workersForm.num_workers = val.current_workers;
        }
      },
    },
  },
  methods: {
    setTab(tab) {
      this.activeTab = tab;
      if (tab === 'server') window.location.hash = '#/server';
      else window.location.hash = '#/services';
    },
    setWorkersPreset(n) {
      this.workersForm.num_workers = Math.max(1, Math.min(64, n));
    },
    incrementWorkers() {
      if (this.workersForm.num_workers < 64) {
        this.workersForm.num_workers++;
      }
    },
    decrementWorkers() {
      if (this.workersForm.num_workers > 1) {
        this.workersForm.num_workers--;
      }
    },
    async saveWorkersConfig() {
      this.savingWorkers = true;
      try {
        await this.$store.dispatch('saveServerWorkers', this.workersForm.num_workers);
      } finally {
        this.savingWorkers = false;
      }
    },
    refresh() {
      this.$store.dispatch('fetchSettings');
      this.$store.dispatch('fetchServices');
      this.$store.dispatch('fetchServerMetrics');
    },
    syncTabFromHash() {
      const hash = window.location.hash.replace(/^#\/?/, '');
      if (hash === 'overview') this.activeTab = 'overview';
      else this.activeTab = 'server';
    },
  },
  mounted() {
    this.syncTabFromHash();
    window.addEventListener('hashchange', this.syncTabFromHash);
    this.refresh();
  },
  unmounted() {
    window.removeEventListener('hashchange', this.syncTabFromHash);
  },
};
