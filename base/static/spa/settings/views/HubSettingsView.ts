// @ts-nocheck
export const HubSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-hub' },
  data() {
    return {
      licenseKeyInput: '',
      activating: false,
      syncing: false,
    };
  },
  computed: {
    licenseInfo() {
      return this.$store.state.licenseInfo;
    },
  },
  methods: {
    async activateLicense() {
      if (!this.licenseKeyInput.trim()) return;
      this.activating = true;
      try {
        await this.$store.dispatch('activateLicense', this.licenseKeyInput.trim());
      } finally {
        this.activating = false;
      }
    },
    async syncHub() {
      this.syncing = true;
      try {
        await this.$store.dispatch('syncHub');
      } finally {
        this.syncing = false;
      }
    },
    refresh() {
      this.$store.dispatch('fetchLicense');
    },
  },
  mounted() {
    this.refresh();
  },
};
