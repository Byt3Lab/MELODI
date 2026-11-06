export const ThemeCustomizeView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      form: {
        name: '',
        title: '',
        description: '',
        is_dark: false,
        tokens: {
          color_primary: '#002a4e',
          color_accent: '#0b5ed7',
          color_bg: '#f1f5f9',
          color_surface: '#ffffff',
          color_text: '#0f172a',
          color_border: '#e2e8f0',
        },
      },
      saving: false,
    };
  },

  methods: {
    goBack() {
      this.$router.push('/list');
    },

    async saveTheme() {
      this.saving = true;
      try {
        const ok = await this.$store.dispatch('saveTheme', this.form);
        if (ok) {
          this.$router.push('/list');
        }
      } finally {
        this.saving = false;
      }
    },
  },

  template: { el: '#tpl-appearance-customize' },
};
