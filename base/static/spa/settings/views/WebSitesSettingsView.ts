// @ts-nocheck
export const WebSitesSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-websites' },
  data() {
    return {
      switching: false,
      switchingSite: null,
      viewMode: 'table', // 'table' | 'grid'
      searchQuery: '',
    };
  },
  computed: {
    websites() {
      return this.$store.state.websites || [];
    },
    activeWebSite() {
      return this.$store.state.activeWebSite || 'base';
    },
    sitesCount() {
      return this.websites.length;
    },
    filteredWebsites() {
      const q = (this.searchQuery || '').trim().toLowerCase();
      if (!q) return this.websites;
      return this.websites.filter((s) => {
        const name = (s.name || '').toLowerCase();
        const title = (s.title || '').toLowerCase();
        const mod = (s.module_name || '').toLowerCase();
        const desc = (s.description || '').toLowerCase();
        return name.includes(q) || title.includes(q) || mod.includes(q) || desc.includes(q);
      });
    },
  },
  methods: {
    setViewMode(mode) {
      this.viewMode = mode;
    },
    async activateSite(site) {
      const moduleName = typeof site === 'string' ? site : (site && site.module_name);
      if (!moduleName || this.switching) return;

      this.switching = true;
      this.switchingSite = moduleName;
      try {
        await this.$store.dispatch('setActiveWebSite', moduleName);
      } finally {
        this.switching = false;
        this.switchingSite = null;
      }
    },
    async setDefaultSite(site) {
      return this.activateSite(site);
    },
    async clearActiveSite() {
      if (this.switching) return;
      this.switching = true;
      try {
        await this.$store.dispatch('clearActiveWebSite');
      } finally {
        this.switching = false;
      }
    },
    refresh() {
      this.$store.dispatch('fetchWebSites');
    },
  },
  mounted() {
    this.refresh();
  },
};
