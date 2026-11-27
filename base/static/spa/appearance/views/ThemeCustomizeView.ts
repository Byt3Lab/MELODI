// @ts-nocheck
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
          color_bg: '#f8fafc',
          color_surface: '#ffffff',
          color_text: '#0f172a',
          color_border: '#e2e8f0',
        },
      },
      saving: false,
    };
  },

  computed: {
    previewContainerStyle() {
      return {
        backgroundColor: this.form.tokens.color_bg,
        color: this.form.tokens.color_text,
        borderColor: this.form.tokens.color_border,
      };
    },
    surfaceCardStyle() {
      return {
        backgroundColor: this.form.tokens.color_surface,
        borderColor: this.form.tokens.color_border,
        color: this.form.tokens.color_text,
      };
    },
    primaryBtnStyle() {
      return {
        backgroundColor: this.form.tokens.color_primary,
        borderColor: this.form.tokens.color_primary,
        color: '#ffffff',
      };
    },
    accentBtnStyle() {
      return {
        backgroundColor: this.form.tokens.color_accent,
        borderColor: this.form.tokens.color_accent,
        color: '#ffffff',
      };
    },
    badgePrimaryStyle() {
      return {
        backgroundColor: this.form.tokens.color_primary,
        color: '#ffffff',
      };
    },
    badgeAccentStyle() {
      return {
        backgroundColor: this.form.tokens.color_accent,
        color: '#ffffff',
      };
    },
    inputStyle() {
      return {
        backgroundColor: this.form.tokens.color_surface,
        borderColor: this.form.tokens.color_border,
        color: this.form.tokens.color_text,
      };
    },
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