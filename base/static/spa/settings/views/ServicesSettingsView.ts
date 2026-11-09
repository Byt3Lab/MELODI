// @ts-nocheck
export const ServicesSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-services' },
  data() {
    return {
      activeTab: 'overview',
      reloadingPm: false,
      savingWs: false,
      savingWorkers: false,
      savingPm: false,

      // --- Tests Interactifs ---
      testingRedis: false,
      redisTestResult: null,
      testingWs: false,
      wsTestResult: null,
      testingPm: false,
      pmTestResult: null,

      // --- Configuration WebSocket & Cluster ---
      wsForm: {
        websocket_scale_mode: 'autonome',
        websocket_redis_host: 'localhost',
        websocket_redis_port: 6379,
        websocket_redis_password: '',
        websocket_redis_channel_prefix: 'melodi_ws',
        websocket_host: '127.0.0.1',
        websocket_port: 8070,
        websocket_secret: 'melodi_ws_secret_456',
        websocket_ssl_enabled: false,
      },

      // --- Configuration Workers Hypercorn ---
      workersForm: {
        num_workers: 1,
      },

      // --- Configuration Process Manager ---
      pmForm: {
        process_manager_enabled: true,
        custom_process_manager_url: '',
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
    pmStatus() {
      return this.$store.state.pmStatus;
    },
    wsStatus() {
      return this.$store.state.wsStatus;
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
          this.wsForm.websocket_scale_mode = val.websocket_scale_mode || 'autonome';
          this.wsForm.websocket_redis_host = val.websocket_redis_host || 'localhost';
          this.wsForm.websocket_redis_port = parseInt(val.websocket_redis_port, 10) || 6379;
          this.wsForm.websocket_redis_password = val.websocket_redis_password || '';
          this.wsForm.websocket_redis_channel_prefix = val.websocket_redis_channel_prefix || 'melodi_ws';
          this.wsForm.websocket_host = val.websocket_host || '127.0.0.1';
          this.wsForm.websocket_port = parseInt(val.websocket_port, 10) || 8070;
          this.wsForm.websocket_secret = val.websocket_secret || 'melodi_ws_secret_456';
          this.wsForm.websocket_ssl_enabled = val.websocket_ssl_enabled === 'true' || val.websocket_ssl_enabled === true;

          const w = parseInt(val.num_workers, 10);
          this.workersForm.num_workers = isNaN(w) ? 1 : Math.max(1, Math.min(64, w));

          this.pmForm.process_manager_enabled = val.process_manager_enabled !== 'false' && val.process_manager_enabled !== false;
          this.pmForm.custom_process_manager_url = val.custom_process_manager_url || '';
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
      if (tab === 'ws') window.location.hash = '#/websocket';
      else if (tab === 'server') window.location.hash = '#/server';
      else if (tab === 'pm') window.location.hash = '#/process-manager';
      else window.location.hash = '#/services';
    },

    // ─── GESTION WEBSOCKET & CLUSTER ──────────────────────────────────────────
    async saveWsConfig() {
      this.savingWs = true;
      try {
        await this.$store.dispatch('saveSettings', {
          websocket_scale_mode: this.wsForm.websocket_scale_mode,
          websocket_redis_host: this.wsForm.websocket_redis_host,
          websocket_redis_port: this.wsForm.websocket_redis_port,
          websocket_redis_password: this.wsForm.websocket_redis_password,
          websocket_redis_channel_prefix: this.wsForm.websocket_redis_channel_prefix,
          websocket_host: this.wsForm.websocket_host,
          websocket_port: this.wsForm.websocket_port,
          websocket_secret: this.wsForm.websocket_secret,
          websocket_ssl_enabled: this.wsForm.websocket_ssl_enabled,
        });
      } finally {
        this.savingWs = false;
      }
    },

    async testRedisConnection() {
      this.testingRedis = true;
      this.redisTestResult = null;
      try {
        const res = await this.$store.dispatch('testConnection', {
          type: 'websocket_redis',
          websocket_redis_host: this.wsForm.websocket_redis_host,
          websocket_redis_port: this.wsForm.websocket_redis_port,
          websocket_redis_password: this.wsForm.websocket_redis_password,
        });
        this.redisTestResult = res;
      } finally {
        this.testingRedis = false;
      }
    },

    async testWsConnection() {
      this.testingWs = true;
      this.wsTestResult = null;
      try {
        const res = await this.$store.dispatch('testConnection', {
          type: 'websocket',
          websocket_host: this.wsForm.websocket_host,
          websocket_port: this.wsForm.websocket_port,
          websocket_secret: this.wsForm.websocket_secret,
        });
        this.wsTestResult = res;
      } finally {
        this.testingWs = false;
      }
    },

    // ─── GESTION DES WORKERS HYPERCORN ───────────────────────────────────────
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

    // ─── GESTION DU PROCESS MANAGER ──────────────────────────────────────────
    async savePmConfig() {
      this.savingPm = true;
      try {
        await this.$store.dispatch('saveSettings', {
          process_manager_enabled: this.pmForm.process_manager_enabled,
          custom_process_manager_url: this.pmForm.custom_process_manager_url,
        });
      } finally {
        this.savingPm = false;
      }
    },

    async testPmConnection() {
      this.testingPm = true;
      this.pmTestResult = null;
      try {
        const res = await this.$store.dispatch('testConnection', {
          type: 'process_manager',
          process_manager_mode: this.pmForm.process_manager_enabled ? 'native' : 'disabled',
        });
        this.pmTestResult = res;
      } finally {
        this.testingPm = false;
      }
    },

    async reloadPm() {
      this.reloadingPm = true;
      try {
        await this.$store.dispatch('reloadProcessManager');
      } finally {
        this.reloadingPm = false;
      }
    },

    refresh() {
      this.$store.dispatch('fetchSettings');
      this.$store.dispatch('fetchServices');
      this.$store.dispatch('fetchProcessManager');
      this.$store.dispatch('fetchWebSocket');
      this.$store.dispatch('fetchServerMetrics');
    },

    syncTabFromHash() {
      const hash = window.location.hash.replace(/^#\/?/, '');
      if (hash === 'process-manager') this.activeTab = 'pm';
      else if (hash === 'websocket') this.activeTab = 'ws';
      else if (hash === 'server') this.activeTab = 'server';
      else if (hash === 'services') this.activeTab = 'overview';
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
