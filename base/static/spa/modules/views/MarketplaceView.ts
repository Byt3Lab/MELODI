// @ts-nocheck
let rawSelectedFile = null;

export const MarketplaceView = {
  delimiters: ['[[', ']]'],
  data() {
    const isLocalMode = (window as any).MELODI_SERVER_MODE === 'local';
    return {
      isLocalMode,
      activeTab: isLocalMode ? 'central' : 'hub', // 'central' | 'hub' | 'upload'
      centralModules: [],
      loadingCentral: false,
      installingCentralName: null,
      catalog: [],
      loadingCatalog: false,
      selectedCategory: 'all',
      searchQuery: '',
      installingSlug: null,
      selectedFile: null,
      uploading: false,
      moduleHash: '',
      allowBackup: true,
      allowUpdate: false,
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
      if (tab === 'central') this.loadCentralModules();
    },

    formatFileSize(bytes) {
      if (!bytes && bytes !== 0) return '0 Ko';
      if (bytes < 1024 * 1024) {
        return `${Math.max(1, Math.round(bytes / 1024))} Ko`;
      }
      return `${(bytes / 1024 / 1024).toFixed(2)} Mo`;
    },

    async loadCentralModules() {
      this.loadingCentral = true;
      try {
        const res = await window.melodi.api.get('/api/admin/base/local/modules');
        if (res && res.status === 'ok') {
          this.centralModules = res.modules || [];
        } else {
          this.centralModules = [];
          if (res && res.message) {
            this.notify(res.message, 'warning', 'Serveur Central');
          }
        }
      } catch (e) {
        this.notify(e.message || 'Impossible de contacter le Serveur Central', 'danger', 'Erreur');
      } finally {
        this.loadingCentral = false;
      }
    },

    async installFromCentral(m) {
      const modName = m.name || m.slug;
      if (!modName) return;
      this.installingCentralName = modName;
      try {
        const res = await window.melodi.api.post('/api/admin/base/local/modules/install', {
          module_name: modName,
        });
        if (res && (res.status === 'ok' || res.success)) {
          this.notify(res.message || `Module '${modName}' installé depuis le Central !`, 'success', 'Installation réussie');
          setTimeout(() => {
            this.$router.push('/list');
          }, 1000);
        } else {
          this.notify((res && (res.message || res.error)) || `Échec d'installation de ${modName}`, 'danger', 'Erreur');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger', 'Erreur');
      } finally {
        this.installingCentralName = null;
      }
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
      const file = files && files[0] ? files[0] : null;
      rawSelectedFile = file;
      this.selectedFile = file ? { name: file.name, size: file.size } : null;
    },

    onDrop(e) {
      this.isDragging = false;
      const files = e.dataTransfer.files;
      if (files && files[0] && files[0].name.endsWith('.zip')) {
        const file = files[0];
        rawSelectedFile = file;
        this.selectedFile = { name: file.name, size: file.size };
      } else {
        this.notify('Veuillez déposer un fichier archive .zip valide.', 'warning', 'Format invalide');
      }
    },

    async uploadModule() {
      if (!rawSelectedFile || this.uploading) return;
      this.uploading = true;
      try {
        const formData = new FormData();
        formData.append('file', rawSelectedFile, rawSelectedFile.name);
        if (this.moduleHash) formData.append('module_hash', this.moduleHash);
        formData.append('allow_backup', this.allowBackup ? 'true' : 'false');
        formData.append('allow_update', this.allowUpdate ? 'true' : 'false');

        const httpRes = await fetch('/api/base/install-module', {
          method: 'POST',
          body: formData,
          credentials: 'same-origin',
        });
        const res = await httpRes.json();

        if (res && res.success) {
          const msg = res.message || 'Module installé avec succès';
          this.notify(msg, 'success', 'Installation réussie');
          rawSelectedFile = null;
          this.selectedFile = null;
          setTimeout(() => {
            this.$router.push('/list');
          }, 1000);
        } else {
          const err = (res && (res.error || res.message)) || 'Échec de l\'installation';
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
    if (this.isLocalMode) {
      this.loadCentralModules();
    } else {
      this.loadCatalog();
    }
  },

  template: { el: '#tpl-modules-marketplace' },
};
