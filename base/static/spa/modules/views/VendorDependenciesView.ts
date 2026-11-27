// @ts-nocheck

function drainEffects() {
  const root = document.getElementById('modules-app');
  const app = root?.__melodijs_instance?.app;
  if (app && Array.isArray(app._mountedComponents)) {
    app._mountedComponents.forEach((comp) => {
      let max = 15;
      while (comp && comp._postMountEffects && comp._postMountEffects.length > 0 && max > 0) {
        const effects = comp._postMountEffects;
        comp._postMountEffects = [];
        effects.forEach((fn) => {
          try { fn(); } catch (e) { /* ignore */ }
        });
        max--;
      }
    });
  }
}

export const VendorDependenciesView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      searchQuery: '',
      filterMode: 'all', // 'all' | 'shared' | 'isolated' | 'orphans'
      loading: false,
      cleaning: false,
      installing: false,
      uninstallingPackage: null,
      newPackageSpec: '',
      newPackageMode: 'shared',
      newPackageModule: '',
      toasts: [],
    };
  },

  computed: {
    vendorStatus() {
      return this.$store.state.vendorStatus || {
        shared_packages: {},
        isolated_modules: {},
        orphans: [],
        total_shared: 0,
        total_isolated: 0,
        total_orphans: 0,
      };
    },

    modules() {
      return this.$store.state.modules || [];
    },

    sharedPackagesList() {
      const pkgs = this.vendorStatus.shared_packages || {};
      const q = (this.searchQuery || '').toLowerCase().trim();
      const list = Object.keys(pkgs).map((name) => {
        const data = pkgs[name] || {};
        const usedBy = Array.isArray(data.used_by) ? data.used_by : [];
        const requiredByPackages = Array.isArray(data.required_by_packages) ? data.required_by_packages : [];
        const isTransitive = Boolean(data.is_transitive || requiredByPackages.length > 0);
        const isOrphan = usedBy.length === 0 && requiredByPackages.length === 0;
        const canUninstall = data.can_uninstall !== undefined ? Boolean(data.can_uninstall) : isOrphan;
        return {
          name: name,
          version: data.version || 'unknown',
          raw_req: data.raw_req || name,
          used_by: usedBy,
          required_by_packages: requiredByPackages,
          is_transitive: isTransitive,
          is_orphan: isOrphan,
          can_uninstall: canUninstall,
        };
      });

      return list.filter((p) => {
        if (this.filterMode === 'orphans' && !p.is_orphan) return false;
        if (q) {
          const matchName = p.name.toLowerCase().includes(q);
          const matchReq = p.raw_req.toLowerCase().includes(q);
          const matchUsed = p.used_by.some((u) => u.toLowerCase().includes(q));
          const matchRequired = p.required_by_packages.some((r) => r.toLowerCase().includes(q));
          return matchName || matchReq || matchUsed || matchRequired;
        }
        return true;
      });
    },

    isolatedList() {
      const detailsMap = this.vendorStatus.isolated_details;
      const isoMap = detailsMap || this.vendorStatus.isolated_modules || {};
      const q = (this.searchQuery || '').toLowerCase().trim();
      const list = [];
      Object.keys(isoMap).forEach((modName) => {
        const pkgs = isoMap[modName] || {};
        Object.keys(pkgs).forEach((pkgName) => {
          const val = pkgs[pkgName];
          const isObj = val && typeof val === 'object';
          list.push({
            module_name: modName,
            package_name: pkgName,
            version: isObj ? (val.version || 'unknown') : val,
            is_transitive: isObj ? Boolean(val.is_transitive) : false,
            required_by_packages: isObj && Array.isArray(val.required_by_packages) ? val.required_by_packages : [],
          });
        });
      });

      list.sort((a, b) => {
        if (a.module_name !== b.module_name) return a.module_name.localeCompare(b.module_name);
        if (a.is_transitive !== b.is_transitive) return a.is_transitive ? 1 : -1;
        return a.package_name.localeCompare(b.package_name);
      });

      return list.filter((item) => {
        if (q) {
          return item.module_name.toLowerCase().includes(q) || item.package_name.toLowerCase().includes(q);
        }
        return true;
      });
    },
  },

  methods: {
    goBack() {
      this.$router.push('/');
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

    async refresh() {
      this.loading = true;
      try {
        await this.$store.dispatch('fetchVendorStatus');
        setTimeout(drainEffects, 50);
      } finally {
        this.loading = false;
      }
    },

    async cleanOrphans() {
      if (!confirm('Confirmez-vous le nettoyage des paquets orphelins ? Ceux-ci ne sont plus utilisés par aucun module actif.')) {
        return;
      }
      this.cleaning = true;
      try {
        const res = await this.$store.dispatch('cleanOrphanPackages');
        if (res && res.success) {
          this.notify(`${res.count} paquet(s) orphelin(s) supprimé(s) du vendor avec succès.`, 'success', 'Nettoyage terminé');
        } else {
          this.notify(this.$store.state.error || 'Erreur lors du nettoyage des orphelins', 'danger');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger');
      } finally {
        this.cleaning = false;
        setTimeout(drainEffects, 50);
      }
    },

    async uninstallPackage(pkgName) {
      if (!confirm(`Confirmez-vous la désinstallation définitive de la bibliothèque "${pkgName}" ? Aucun module ne l'utilise.`)) {
        return;
      }
      this.uninstallingPackage = pkgName;
      try {
        const res = await this.$store.dispatch('uninstallPythonPackage', { packageName: pkgName });
        if (res && res.success) {
          this.notify(`Bibliothèque "${pkgName}" désinstallée avec succès.`, 'success', 'Désinstallation terminée');
        } else {
          this.notify(res.error || 'Erreur lors de la désinstallation', 'danger');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger');
      } finally {
        this.uninstallingPackage = null;
        setTimeout(drainEffects, 50);
      }
    },

    async unisolate(moduleName, packageName) {
      if (!confirm(`Supprimer l'isolation de "${packageName}" pour le module "${moduleName}" ? Le module basculera sur la version mutualisée.`)) {
        return;
      }
      try {
        const res = await this.$store.dispatch('unisolatePackage', {
          moduleName: moduleName,
          packageName: packageName,
        });
        if (res && res.success) {
          this.notify(res.message, 'success', 'Isolation révoquée');
        } else {
          this.notify(this.$store.state.error || 'Erreur lors de la suppression de l\'isolation', 'danger');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger');
      } finally {
        setTimeout(drainEffects, 50);
      }
    },

    async installPackage() {
      const spec = (this.newPackageSpec || '').trim();
      if (!spec) {
        this.notify('Veuillez spécifier un nom de paquet valide (ex: requests>=2.31.0)', 'warning');
        return;
      }
      if (this.newPackageMode === 'isolated' && !this.newPackageModule) {
        this.notify('Veuillez sélectionner un module cible pour l\'installation isolée', 'warning');
        return;
      }

      this.installing = true;
      try {
        const res = await this.$store.dispatch('installPythonPackage', {
          packageSpec: spec,
          mode: this.newPackageMode,
          moduleName: this.newPackageModule,
        });
        if (res && res.success) {
          this.notify(res.message, 'success', 'Installation terminée');
          this.newPackageSpec = '';
        } else {
          this.notify(this.$store.state.error || 'Erreur lors de l\'installation du paquet', 'danger');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger');
      } finally {
        this.installing = false;
        setTimeout(drainEffects, 50);
      }
    },
  },

  mounted() {
    this.refresh();
    if (!this.modules || this.modules.length === 0) {
      this.$store.dispatch('fetchModules');
    }
  },

  hooks: {
    mounted() {
      this.refresh();
      if (!this.modules || this.modules.length === 0) {
        this.$store.dispatch('fetchModules');
      }
    },
  },

  template: { el: '#tpl-modules-vendor' },
};
