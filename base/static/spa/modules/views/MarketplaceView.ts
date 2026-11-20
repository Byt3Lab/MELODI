// @ts-nocheck
export const MarketplaceView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      activeTab: 'hub', // 'hub' ou 'upload'
      catalog: [],
      loadingCatalog: false,
      selectedCategory: 'all',
      searchQuery: '',
      installingSlug: null,
      selectedFile: null,
      uploading: false,
      moduleHash: '',
      allowBackup: true,
      isDragging: false,
      toasts: [],
    };
  },

  computed: {
    filteredCatalog() {
      const q = (this.searchQuery || '').toLowerCase().trim();
      const cat = this.selectedCategory;
      return this.catalog.filter((m) => {
        if (cat !== 'all' && m.category !== cat) return false;
        if (q) {
          const nameMatch = (m.name || '').toLowerCase().includes(q);
          const descMatch = (m.description || '').toLowerCase().includes(q);
          return nameMatch || descMatch;
        }
        return true;
      });
    },
  },

  methods: {
    goBack() {
      this.$router.push('/list');
    },

    notify(message, type = 'success', title = null) {
      const defaultTitle = type === 'success' ? 'Opération réussie' : (type === 'danger' ? 'Erreur' : 'Information');
      const toast = {
        id: Date.now() + Math.random(),
        type: type,
        title: title || defaultTitle,
        message: message,
      };
      this.toasts = [...this.toasts, toast];

      setTimeout(() => {
        this.removeToast(toast.id);
      }, 4500);
    },

    removeToast(id) {
      this.toasts = this.toasts.filter((t) => t.id !== id);
    },

    setTab(tab) {
      this.activeTab = tab;
      if (tab === 'hub') this.loadCatalog();
    },

    async loadCatalog() {
      this.loadingCatalog = true;
      try {
        const res = await window.melodi.api.get('/api/base/modules/hub-catalog');
        if (res) {
          this.catalog = res.data || res.catalog || (Array.isArray(res) ? res : []);
        }
      } catch (e) {
        console.warn('Erreur chargement catalogue Hub', e);
      } finally {
        this.loadingCatalog = false;
      }
    },

    async installRemote(m) {
      if (!confirm(`Installer le module ${m.name} depuis Melodi Hub ?`)) return;
      this.installingSlug = m.slug;
      try {
        const res = await window.melodi.api.post('/api/base/install-remote-module', {
          download_url: m.download_url,
          module_hash: m.signature_hash || '',
          allow_update: true,
          allow_upgrade: true,
          allow_backup: true,
        });
        const msg = (res && (res.message || (res.data && res.data.message))) || 'Module installé avec succès !';
        if (res && (res.success || res.message || (res.data && (res.data.message || res.data.success)))) {
          this.notify(msg, 'success', 'Installation réussie');
          setTimeout(() => {
            this.$router.push('/list');
          }, 1200);
        } else {
          const err = (res && (res.error || (res.data && res.data.error))) || 'Échec de l\'installation';
          this.notify(err, 'danger', 'Erreur d\'installation');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger', 'Erreur');
      } finally {
        this.installingSlug = null;
      }
    },

    onFileSelected(e) {
      const files = e.target.files;
      this.selectedFile = files && files[0] ? files[0] : null;
    },

    onDrop(e) {
      this.isDragging = false;
      const files = e.dataTransfer.files;
      if (files && files[0] && files[0].name.endsWith('.zip')) {
        this.selectedFile = files[0];
      } else {
        this.notify('Veuillez déposer un fichier archive .zip valide.', 'warning', 'Format invalide');
      }
    },

    async uploadModule() {
      if (!this.selectedFile) return;
      this.uploading = true;
      try {
        const formData = new FormData();
        formData.append('file', this.selectedFile);
        if (this.moduleHash) formData.append('module_hash', this.moduleHash);
        formData.append('allow_backup', this.allowBackup ? 'true' : 'false');

        const res = await window.melodi.api.post('/api/base/install-module', formData, {
          headers: { 'Content-Type': 'multipart/form-data' },
        });

        if (res && (res.success || res.message || (res.data && (res.data.message || res.data.success)))) {
          const msg = (res && (res.message || (res.data && res.data.message))) || 'Module installé avec succès';
          this.notify(msg, 'success', 'Installation réussie');
          setTimeout(() => {
            this.$router.push('/list');
          }, 1200);
        } else {
          const err = (res && (res.error || (res.data && res.data.error))) || 'Échec de l\'installation';
          this.notify(err, 'danger', 'Erreur d\'installation');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger', 'Erreur');
      } finally {
        this.uploading = false;
      }
    },
  },

  mounted() {
    this.loadCatalog();
  },

  template: { el: '#tpl-modules-marketplace' },
};
