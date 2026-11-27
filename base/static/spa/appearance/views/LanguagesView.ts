// @ts-nocheck
export const LanguagesView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      modulesMap: {},
      systemLanguages: [],
      loading: false,
      switching: false,
      activeLang: 'fr',
      defaultLang: 'fr',
      moduleSearch: '',
      moduleFilter: 'all',
      successMessage: null,
      errorMessage: null,
      deletingKey: null,

      // Modale Dictionnaire
      showTranslationsModal: false,
      loadingTranslations: false,
      translations: {},
      translationSearch: '',
      dictModuleTitle: '',
      dictLangCode: '',

      // Modale Installation (Hub ou Upload ZIP)
      showInstallModal: false,
      installTargetModule: null,
      installTab: 'hub',
      modalError: null,
      modalSuccess: null,

      // Hub
      loadingHub: false,
      hubError: null,
      hubPacks: [],
      hubSearch: '',
      installingPack: false,
      installingCode: null,

      // Upload ZIP
      selectedZipFile: null,
      forceUploadInstall: false,
      uploadingZip: false,
    };
  },

  computed: {
    modulesList() {
      const list = Object.values(this.modulesMap || {});
      return list.sort((a: any, b: any) => {
        if (a.name === 'base') return -1;
        if (b.name === 'base') return 1;
        if (Boolean(a.is_active) !== Boolean(b.is_active)) {
          return a.is_active ? -1 : 1;
        }
        return String(a.title || a.name).localeCompare(String(b.title || b.name));
      });
    },

    totalModulesCount() {
      return this.modulesList.length;
    },

    filteredModules() {
      const q = (this.moduleSearch || '').toLowerCase().trim();
      return this.modulesList.filter((mod: any) => {
        if (this.moduleFilter === 'active' && !mod.is_active) return false;
        if (this.moduleFilter === 'with_langs' && (!mod.langs || !mod.langs.length)) return false;
        if (!q) return true;
        const nameMatch = String(mod.name || '').toLowerCase().includes(q);
        const titleMatch = String(mod.title || '').toLowerCase().includes(q);
        const langMatch = (mod.langs || []).some(
          (l: any) =>
            String(l.code || '').toLowerCase().includes(q) ||
            String(l.name || '').toLowerCase().includes(q)
        );
        return nameMatch || titleMatch || langMatch;
      });
    },

    filteredTranslations() {
      const q = (this.translationSearch || '').toLowerCase().trim();
      const res: Record<string, any> = {};
      for (const [k, v] of Object.entries(this.translations || {})) {
        if (!q || k.toLowerCase().includes(q) || String(v).toLowerCase().includes(q)) {
          res[k] = v;
        }
      }
      return res;
    },

    filteredHubPacks() {
      const q = (this.hubSearch || '').toLowerCase().trim();
      if (!q) return this.hubPacks || [];
      return (this.hubPacks || []).filter((p: any) => {
        const code = String(p.code || p.lang_code || '').toLowerCase();
        const name = String(p.name || p.native_name || '').toLowerCase();
        const desc = String(p.description || '').toLowerCase();
        return code.includes(q) || name.includes(q) || desc.includes(q);
      });
    },
  },

  methods: {
    goBack() {
      this.$router.push('/list');
    },

    formatBytes(bytes: number) {
      if (!bytes || bytes <= 0) return '0 o';
      const sizes = ['o', 'Ko', 'Mo', 'Go'];
      const i = Math.floor(Math.log(bytes) / Math.log(1024));
      return `${(bytes / Math.pow(1024, i)).toFixed(i > 0 ? 1 : 0)} ${sizes[i]}`;
    },

    async loadAll() {
      this.loading = true;
      this.errorMessage = null;
      try {
        const [adminRes, sysRes] = await Promise.all([
          fetch('/api/base/languages/modules', { credentials: 'same-origin' }),
          fetch('/api/base/languages', { credentials: 'same-origin' }),
        ]);

        const adminJson = await adminRes.json();
        if (adminRes.ok && adminJson && adminJson.modules) {
          this.modulesMap = adminJson.modules;
          if (adminJson.default_lang) this.defaultLang = adminJson.default_lang;
          if (adminJson.current_lang) this.activeLang = adminJson.current_lang;
        } else {
          this.errorMessage = adminJson?.error || 'Impossible de charger les langues des modules.';
        }

        const sysJson = await sysRes.json();
        if (sysRes.ok && sysJson && sysJson.success && sysJson.data) {
          this.systemLanguages = sysJson.data.languages || [];
          if (sysJson.data.current_lang) this.activeLang = sysJson.data.current_lang;
          if (sysJson.data.default_lang) this.defaultLang = sysJson.data.default_lang;
        }
      } catch (e: any) {
        this.errorMessage = e?.message || 'Erreur réseau lors du chargement des langues.';
      } finally {
        this.loading = false;
      }
    },

    async switchLanguage(code: string) {
      if (!code || code === this.activeLang) return;
      this.switching = true;
      this.errorMessage = null;
      try {
        const res = await fetch('/api/base/languages/switch', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'same-origin',
          body: JSON.stringify({ lang: code }),
        });
        const data = await res.json();
        if (res.ok && data && data.success) {
          this.activeLang = code;
          window.location.reload();
        } else {
          this.errorMessage = data?.error?.message || data?.error || 'Impossible de changer de langue.';
        }
      } catch (e: any) {
        this.errorMessage = e?.message || 'Erreur réseau lors du changement de langue.';
      } finally {
        this.switching = false;
      }
    },

    async viewTranslations(mod: any, langCode: string) {
      this.showTranslationsModal = true;
      this.loadingTranslations = true;
      this.translations = {};
      this.translationSearch = '';
      this.dictModuleTitle = mod.title || mod.name;
      this.dictLangCode = langCode;

      try {
        const url = `/api/base/languages/translations?lang=${encodeURIComponent(langCode)}&module=${encodeURIComponent(mod.name)}`;
        const res = await fetch(url, { credentials: 'same-origin' });
        const json = await res.json();
        if (res.ok && json && json.success && json.data) {
          this.translations = json.data.translations || {};
        }
      } catch (e) {
        console.warn('Erreur chargement traductions', e);
      } finally {
        this.loadingTranslations = false;
      }
    },

    async deleteModuleLanguage(mod: any, lang: any) {
      if (!confirm(`Supprimer le pack de langue « ${lang.name || lang.code} » (${lang.code}) du module « ${mod.title || mod.name} » ?`)) {
        return;
      }
      this.deletingKey = `${mod.name}:${lang.code}`;
      this.errorMessage = null;
      this.successMessage = null;
      try {
        const res = await fetch('/api/base/languages/delete', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'same-origin',
          body: JSON.stringify({ module: mod.name, code: lang.code }),
        });
        const json = await res.json();
        if (res.ok && json && json.status === 'success') {
          this.successMessage = json.message || `Langue ${lang.code} supprimée.`;
          await this.loadAll();
        } else {
          this.errorMessage = json?.error || 'Impossible de supprimer cette langue.';
        }
      } catch (e: any) {
        this.errorMessage = e?.message || 'Erreur réseau lors de la suppression.';
      } finally {
        this.deletingKey = null;
      }
    },

    openInstallModal(mod: any, initialTab = 'hub') {
      this.installTargetModule = mod;
      this.installTab = initialTab;
      this.showInstallModal = true;
      this.modalError = null;
      this.modalSuccess = null;
      this.hubSearch = '';
      this.hubPacks = [];
      this.hubError = null;
      this.selectedZipFile = null;
      this.forceUploadInstall = false;

      if (initialTab === 'hub') {
        this.fetchHubLanguages();
      }
    },

    closeInstallModal() {
      this.showInstallModal = false;
      this.installTargetModule = null;
      this.modalError = null;
      this.modalSuccess = null;
      this.selectedZipFile = null;
    },

    switchInstallTab(tab: string) {
      this.installTab = tab;
      this.modalError = null;
      this.modalSuccess = null;
      if (tab === 'hub' && !this.hubPacks.length && !this.loadingHub) {
        this.fetchHubLanguages();
      }
    },

    isLangInstalledOnTarget(code: string) {
      if (!this.installTargetModule || !code) return false;
      const target = String(code).toLowerCase();
      return (this.installTargetModule.langs || []).some(
        (l: any) => String(l.code || '').toLowerCase() === target
      );
    },

    async fetchHubLanguages() {
      if (!this.installTargetModule) return;
      this.loadingHub = true;
      this.hubError = null;
      try {
        const url = `/api/base/languages/hub?module=${encodeURIComponent(this.installTargetModule.name)}`;
        const res = await fetch(url, { credentials: 'same-origin' });
        const json = await res.json();
        if (res.ok && json) {
          this.hubPacks = json.languages || [];
          if (!json.success && json.error) {
            this.hubError = json.error;
          }
        } else {
          this.hubError = json?.error || 'Impossible de récupérer le catalogue du Hub.';
        }
      } catch (e: any) {
        this.hubError = e?.message || 'Erreur réseau lors de la consultation du Hub.';
      } finally {
        this.loadingHub = false;
      }
    },

    async installFromHub(pack: any) {
      if (!this.installTargetModule) return;
      const code = pack.code || pack.lang_code;
      if (!pack.download_url) {
        this.modalError = "URL de téléchargement manquante pour ce pack du Hub.";
        return;
      }
      this.installingPack = true;
      this.installingCode = code;
      this.modalError = null;
      this.modalSuccess = null;
      try {
        const res = await fetch('/api/base/languages/install-from-hub', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'same-origin',
          body: JSON.stringify({
            download_url: pack.download_url,
            module: this.installTargetModule.name,
            signature_hash: pack.signature_hash || pack.hash || null,
          }),
        });
        const json = await res.json();
        if (res.ok && json && json.status === 'success') {
          this.modalSuccess = json.message || `Langue ${code} installée avec succès.`;
          this.successMessage = this.modalSuccess;
          await this.loadAll();
          const refreshed = this.modulesMap[this.installTargetModule.name];
          if (refreshed) this.installTargetModule = refreshed;
        } else {
          this.modalError = json?.error || "Échec de l'installation depuis le Hub.";
        }
      } catch (e: any) {
        this.modalError = e?.message || "Erreur réseau lors de l'installation depuis le Hub.";
      } finally {
        this.installingPack = false;
        this.installingCode = null;
      }
    },

    onZipFileSelected(event: any) {
      const file = event?.target?.files?.[0] || null;
      this.selectedZipFile = file;
      this.modalError = null;
      this.modalSuccess = null;
    },

    async uploadLanguageZip() {
      if (!this.installTargetModule || !this.selectedZipFile) return;
      this.uploadingZip = true;
      this.modalError = null;
      this.modalSuccess = null;
      try {
        const formData = new FormData();
        formData.append('file', this.selectedZipFile);
        formData.append('module', this.installTargetModule.name);
        formData.append('force', this.forceUploadInstall ? 'true' : 'false');

        const res = await fetch('/api/base/languages/upload', {
          method: 'POST',
          credentials: 'same-origin',
          body: formData,
        });
        const json = await res.json();
        if (res.ok && json && json.status === 'success') {
          this.modalSuccess = json.message || 'Archive de langue installée avec succès.';
          this.successMessage = this.modalSuccess;
          this.selectedZipFile = null;
          if (this.$refs.zipFileInput) {
            this.$refs.zipFileInput.value = '';
          }
          await this.loadAll();
          const refreshed = this.modulesMap[this.installTargetModule.name];
          if (refreshed) this.installTargetModule = refreshed;
        } else {
          this.modalError = json?.error || "Erreur lors de l'installation de l'archive ZIP.";
        }
      } catch (e: any) {
        this.modalError = e?.message || "Erreur réseau lors de l'upload de l'archive.";
      } finally {
        this.uploadingZip = false;
      }
    },
  },

  mounted() {
    this.loadAll();
  },

  template: { el: '#tpl-appearance-languages' },
};
