// @ts-nocheck
export const StorageSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-storage' },
  data() {
    return {
      busyProviderId: null,
    };
  },
  computed: {
    providers() {
      return this.$store.state.storageProviders || [];
    },
    loading() {
      return !!this.$store.state.storageLoading;
    },
    canWrite() {
      return !!this.$store.state.storageCanWrite;
    },
    defaultId() {
      return this.$store.state.storageDefaultId || 'local';
    },
    activeCount() {
      return this.providers.filter((p) => p.enabled).length;
    },
    isLockedByHost() {
      const hp = this.$store.state.hostingPolicy;
      return !!(hp && hp.enabled && hp.locks && hp.locks.storage);
    },
    canEdit() {
      return this.canWrite && !this.isLockedByHost;
    },
  },
  methods: {
    async refresh() {
      await this.$store.dispatch('fetchStorageProviders');
    },
    async toggleProvider(provider) {
      if (!this.canEdit || this.busyProviderId) return;
      this.busyProviderId = provider.id;
      try {
        await this.$store.dispatch('toggleStorageProvider', {
          id: provider.id,
          enabled: !provider.enabled,
        });
      } finally {
        this.busyProviderId = null;
      }
    },
    async setDefault(provider) {
      if (!this.canEdit || this.busyProviderId || provider.is_default) return;
      this.busyProviderId = provider.id;
      try {
        await this.$store.dispatch('setDefaultStorageProvider', provider.id);
      } finally {
        this.busyProviderId = null;
      }
    },
    hasValidationError(provider) {
      return !!(provider && provider.extra && provider.extra.validation_error);
    },
  },
  mounted() {
    this.refresh();
  },
};
