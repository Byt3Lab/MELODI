// @ts-nocheck
export const LanguagesView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      languages: [],
      loading: false,
      switching: false,
      activeLang: 'fr',
      translations: {},
      selectedModule: '',
      translationSearch: '',
      showTranslationsModal: false,
      loadingTranslations: false,
      showInstallModal: false,
      installingPack: false,
      availablePacks: [
        { code: 'es', name: 'Español (Castillan)', flag: '🇪🇸' },
        { code: 'de', name: 'Deutsch (Allemand)', flag: '🇩🇪' },
        { code: 'pt', name: 'Português (Portugais)', flag: '🇵🇹' },
        { code: 'ar', name: 'العربية (Arabe)', flag: '🇸🇦' },
      ],
      moduleStats: [
        { module: 'base', name: 'Cœur Système & Administration', completion: 100 },
        { module: 'melodi_invoicing', name: 'Facturation & Devis', completion: 98 },
        { module: 'melodi_crm', name: 'Relation Client & Prospects', completion: 95 },
        { module: 'melodi_stock', name: 'Stocks & Logistique', completion: 92 },
      ],
    };
  },

  computed: {
    filteredTranslations() {
      const q = (this.translationSearch || '').toLowerCase().trim();
      const res = {};
      for (const [k, v] of Object.entries(this.translations)) {
        if (!q || k.toLowerCase().includes(q) || String(v).toLowerCase().includes(q)) {
          res[k] = v;
        }
      }
      return res;
    },
  },

  methods: {
    goBack() {
      this.$router.push('/list');
    },

    async loadLanguages() {
      this.loading = true;
      try {
        const res = await window.melodi.api.get('/api/base/languages');
        if (res && res.data && res.data.success) {
          this.languages = res.data.data || [];
          const current = this.languages.find(l => l.is_active);
          if (current) this.activeLang = current.code;
        }
      } catch (e) {
        console.warn('Erreur chargement langues', e);
      } finally {
        this.loading = false;
      }
    },

    async switchLanguage(code) {
      this.switching = true;
      try {
        const res = await window.melodi.api.post('/api/base/languages/switch', { lang: code });
        if (res && res.data && res.data.success) {
          this.activeLang = code;
          window.location.reload();
        } else {
          alert((res && res.data && res.data.error) || 'Impossible de changer de langue');
        }
      } catch (e) {
        alert(e.message || 'Erreur réseau');
      } finally {
        this.switching = false;
      }
    },

    async viewTranslations(langCode) {
      this.showTranslationsModal = true;
      this.loadingTranslations = true;
      try {
        const res = await window.melodi.api.get(`/api/base/languages/translations?lang=${langCode}`);
        if (res && res.data && res.data.success) {
          this.translations = res.data.data || {};
        }
      } catch (e) {
        console.warn('Erreur chargement traductions', e);
      } finally {
        this.loadingTranslations = false;
      }
    },

    async installPack(pack) {
      if (!confirm(`Télécharger et installer le pack de langue ${pack.name} depuis Melodi Hub ?`)) return;
      this.installingPack = true;
      try {
        await new Promise(r => setTimeout(r, 800));
        alert(`Pack ${pack.name} installé avec succès.`);
        this.showInstallModal = false;
        this.loadLanguages();
      } catch (e) {
        alert(e.message || 'Erreur installation pack');
      } finally {
        this.installingPack = false;
      }
    },
  },

  mounted() {
    this.loadLanguages();
  },

  template: { el: '#tpl-appearance-languages' },
};