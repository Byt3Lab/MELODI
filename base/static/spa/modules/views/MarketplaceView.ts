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
      selectedModuleType: 'all', // 'all' | 'base' | 'business'
      searchQuery: '',
      showAdvancedFilters: false,
      selectedAuthor: 'all',
      selectedDistribution: 'all',
      selectedInstallStatus: 'all',
      sortBy: 'name_asc',
      installingSlug: null,
      showDetailModal: false,
      detailModule: null,
      showInstallModal: false,
      installModule: null,
      selectedReleaseVersion: '',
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
    availableAuthors() {
      const set = new Set();
      (this.catalog || []).forEach((m) => {
        if (m && m.author) set.add(m.author);
      });
      return Array.from(set).sort((a, b) => String(a).localeCompare(String(b)));
    },

    activeAdvancedFiltersCount() {
      let count = 0;
      if (this.selectedAuthor !== 'all') count++;
      if (this.selectedDistribution !== 'all') count++;
      if (this.selectedInstallStatus !== 'all') count++;
      if (this.sortBy !== 'name_asc') count++;
      return count;
    },

    hasAnyFilter() {
      return (
        Boolean((this.searchQuery || '').trim()) ||
        this.selectedCategory !== 'all' ||
        this.selectedModuleType !== 'all' ||
        this.activeAdvancedFiltersCount > 0
      );
    },

    filteredCatalog() {
      const q = (this.searchQuery || '').toLowerCase().trim();
      const cat = this.selectedCategory;
      const mType = this.selectedModuleType;
      const author = this.selectedAuthor;
      const dist = this.selectedDistribution;
      const status = this.selectedInstallStatus;

      const list = (this.catalog || []).filter((m) => {
        if (mType !== 'all' && (m.module_type || 'business') !== mType) return false;
        if (cat !== 'all' && m.category !== cat) return false;
        if (author !== 'all' && (m.author || '') !== author) return false;
        if (dist !== 'all') {
          const mDist = m.type_distribution || 'central';
          if (mDist !== dist && mDist !== 'all') return false;
        }
        if (status === 'installed' && !m.installed) return false;
        if (status === 'not_installed' && m.installed) return false;
        if (q) {
          const nameMatch = (m.name || '').toLowerCase().includes(q);
          const titleMatch = (m.title || '').toLowerCase().includes(q);
          const slugMatch = (m.slug || '').toLowerCase().includes(q);
          const authorMatch = (m.author || '').toLowerCase().includes(q);
          const descMatch = (m.description || '').toLowerCase().includes(q);
          return nameMatch || titleMatch || slugMatch || authorMatch || descMatch;
        }
        return true;
      });

      const sorted = [...list];
      if (this.sortBy === 'name_desc') {
        sorted.sort((a, b) => String(b.name || '').localeCompare(String(a.name || '')));
      } else if (this.sortBy === 'author_asc') {
        sorted.sort((a, b) => String(a.author || '').localeCompare(String(b.author || '')));
      } else if (this.sortBy === 'version_desc') {
        sorted.sort((a, b) => String(b.version || '').localeCompare(String(a.version || ''), undefined, { numeric: true }));
      } else {
        sorted.sort((a, b) => String(a.name || '').localeCompare(String(b.name || '')));
      }
      return sorted;
    },

    installModuleReleases() {
      const mod = this.installModule;
      if (!mod) return [];
      if (Array.isArray(mod.releases) && mod.releases.length > 0) {
        return mod.releases;
      }
      return [
        {
          release_id: mod.module_id || mod.slug || 'latest',
          version: mod.version || '1.0.0',
          title: '',
          min_melodi_version: mod.min_melodi_version || '1.0.0',
          description: '',
          download_url: mod.download_url || '',
          signature_hash: mod.signature_hash || '',
          created_at: null,
        },
      ];
    },

    selectedRelease() {
      const rels = this.installModuleReleases;
      if (!rels || rels.length === 0) return null;
      return rels.find((r) => r.version === this.selectedReleaseVersion) || rels[0];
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

    resetFilters() {
      this.searchQuery = '';
      this.selectedCategory = 'all';
      this.selectedModuleType = 'all';
      this.selectedAuthor = 'all';
      this.selectedDistribution = 'all';
      this.selectedInstallStatus = 'all';
      this.sortBy = 'name_asc';
    },

    distributionLabel(dist) {
      if (dist === 'local') return 'Local';
      if (dist === 'all') return 'Central & Local';
      return 'Central';
    },

    formatDate(iso) {
      if (!iso) return '-';
      try {
        const d = new Date(iso);
        if (Number.isNaN(d.getTime())) return iso;
        return d.toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit', year: 'numeric' });
      } catch (e) {
        return iso;
      }
    },

    openDetailModal(m) {
      this.detailModule = m;
      this.showDetailModal = true;
    },

    closeDetailModal() {
      this.showDetailModal = false;
      this.detailModule = null;
    },

    openInstallModal(m) {
      this.showDetailModal = false;
      this.installModule = m;
      const rels = Array.isArray(m.releases) && m.releases.length > 0 ? m.releases : [];
      this.selectedReleaseVersion = (rels[0] && rels[0].version) || m.version || '1.0.0';
      this.showInstallModal = true;
    },

    closeInstallModal() {
      if (this.installingSlug) return;
      this.showInstallModal = false;
      this.installModule = null;
      this.selectedReleaseVersion = '';
    },

    async confirmInstallSelectedRelease() {
      const m = this.installModule;
      const rel = this.selectedRelease;
      if (!m || !rel) return;
      const downloadUrl = rel.download_url || m.download_url;
      if (!downloadUrl) {
        this.notify('Aucune URL de téléchargement disponible pour cette version.', 'danger', 'Erreur');
        return;
      }
      this.installingSlug = m.slug;
      try {
        const res = await window.melodi.api.post('/api/base/install-remote-module', {
          download_url: downloadUrl,
          module_hash: rel.signature_hash || m.signature_hash || '',
          allow_update: true,
          allow_upgrade: true,
          allow_backup: true,
        });
        const msg = (res && (res.message || (res.data && res.data.message))) || `Module ${m.name} v${rel.version} installé avec succès !`;
        if (res && (res.success || res.message || (res.data && (res.data.message || res.data.success)))) {
          this.showInstallModal = false;
          this.installModule = null;
          this.notify(msg, 'success', 'Installation réussie');
          setTimeout(() => {
            this.$router.push('/list');
          }, 1200);
        } else {
          const err = (res && (res.error || (res.data && res.data.error))) || "Échec de l'installation";
          this.notify(err, 'danger', "Erreur d'installation");
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger', 'Erreur');
      } finally {
        this.installingSlug = null;
      }
    },

    async installRemote(m) {
      this.openInstallModal(m);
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
