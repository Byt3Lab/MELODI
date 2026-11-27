// @ts-nocheck
export const ThemesView = {
  delimiters: ['[[', ']]'],
  computed: {
    themes() {
      return this.$store.state.themes || [];
    },
    orgTheme() {
      return this.$store.state.orgTheme;
    },
    loading() {
      return this.$store.state.loading;
    },
    error() {
      return this.$store.state.error;
    },
    successMessage() {
      return this.$store.state.successMessage;
    },
  },

  methods: {
    goToCustomize() {
      this.$router.push('/customize');
    },

    goToLanguages() {
      this.$router.push('/languages');
    },

    editTheme(theme) {
      this.$router.push(`/customize?theme=${encodeURIComponent(theme.name)}`);
    },

    async setDefaultTheme(themeName) {
      await this.$store.dispatch('setOrgTheme', themeName);
    },

    async deleteTheme(themeName) {
      if (confirm(`Voulez-vous supprimer le thème ${themeName} ?`)) {
        await this.$store.dispatch('deleteTheme', themeName);
      }
    },
  },

  mounted() {
    this.$store.dispatch('fetchThemes');
  },

  hooks: {
    mounted() {
      this.$store.dispatch('fetchThemes');
    },
  },

  template: { el: '#tpl-appearance-themes' },
};
