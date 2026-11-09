// @ts-nocheck
export const AuthExtensionsSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-auth' },
  data() {
    return {
      toggling: false,
    };
  },
  computed: {
    filters() {
      return (this.$store.state.authExtensions && this.$store.state.authExtensions.filters) || [];
    },
    extensions() {
      return (this.$store.state.authExtensions && this.$store.state.authExtensions.extensions) || [];
    },
  },
  methods: {
    async toggleFilter(f) {
      if (this.toggling) return;
      this.toggling = true;
      try {
        await this.$store.dispatch('toggleAuthExtension', {
          id: f.id,
          type: 'filter',
          enabled: !f.enabled,
        });
      } finally {
        this.toggling = false;
      }
    },
    async toggleExtension(ext) {
      if (this.toggling) return;
      this.toggling = true;
      try {
        await this.$store.dispatch('toggleAuthExtension', {
          id: ext.id,
          type: 'extension',
          enabled: !ext.enabled,
        });
      } finally {
        this.toggling = false;
      }
    },
    refresh() {
      this.$store.dispatch('fetchAuthExtensions');
    },
  },
  mounted() {
    this.refresh();
  },
};
