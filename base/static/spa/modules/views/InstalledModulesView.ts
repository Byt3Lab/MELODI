// @ts-nocheck

const CLIENT_MODULE_ICONS = {
  melodi_hub: '/static_base_icons?name=hub&fill=4f46e5',
  melodi_treasury: '/static_base_icons?name=account_balance&fill=059669',
  melodi_mcp: '/static_base_icons?name=smart_toy&fill=0284c7',
  melodi_economic: '/static_base_icons?name=trending_up&fill=10b981',
  melodi_project: '/static_base_icons?name=view_kanban&fill=8b5cf6',
  melodi_assets_management: '/static_base_icons?name=inventory_2&fill=f59e0b',
  melodi_pos: '/static_base_icons?name=point_of_sale&fill=06b6d4',
  melodi_accounting: '/static_base_icons?name=calculate&fill=3b82f6',
  melodi_invoicing: '/static_base_icons?name=receipt_long&fill=10b981',
  melodi_wallet: '/static_base_icons?name=account_balance_wallet&fill=6366f1',
  melodi_product: '/static_base_icons?name=category&fill=0891b2',
  melodi_website: '/static_base_icons?name=language&fill=ec4899',
  melodi_automation: '/static_base_icons?name=auto_awesome&fill=f97316',
  melodi_chat: '/static_base_icons?name=forum&fill=14b8a6',
  melodi_communication: '/static_base_icons?name=campaign&fill=0284c7',
  melodi_fastfood: '/static_base_icons?name=fastfood&fill=ea580c',
  melodi_restaurant: '/static_base_icons?name=restaurant&fill=e11d48',
  byt3lab_suku: '/static_base_icons?name=school&fill=7c3aed',
  byt3lab_soko: '/static_base_icons?name=storefront&fill=059669',
  byt3lab_app: '/static_base_icons?name=business&fill=475569',
  bobo_distribution: '/static_base_icons?name=shopping_cart&fill=059669',
  example_supplier: '/static_base_icons?name=local_shipping&fill=0891b2',
  base: '/static_base_icons?name=extension&fill=4f46e5',
};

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

export const InstalledModulesView = {
  delimiters: ['[[', ']]'],
  data() {
    let initialView = 'card';
    try {
      const saved = localStorage.getItem('melodi_modules_view_mode');
      if (saved === 'list' || saved === 'card') initialView = saved;
    } catch (e) {}

    return {
      viewMode: initialView, // 'card' | 'list'
      searchQuery: '',
      filterStatus: '',
      filterPublisher: '',
      filterModuleType: '', // '' | 'base' | 'business'
      selectedModules: [],
      allSelected: false,
      showDetailsModal: false,
      selectedModuleDetail: null,
      detailsTab: 'general', // 'general' | 'modules' | 'python'
      bulkProcessing: false,
      bulkActionType: null,
      activeActions: {}, // { [modName]: 'activating' | 'deactivating' | 'uninstalling' | 'cascade' }
      toasts: [],
      refreshing: false,
      isolatingPackage: null,
      unisolatingPackage: null,
      installingPackage: null,
      // Assistant guidé d'activation
      showActivationModal: false,
      activationTarget: null,
      activationPlan: null,
      loadingActivationPlan: false,
      activationPlanError: null,
      confirmAutoActivateDeps: false,
      installingDepModule: null,
      installingDepPython: null,
    };
  },

  computed: {
    modules() {
      return this.$store.state.modules || [];
    },
    publishers() {
      const counts = {};
      let legacyCount = 0;
      this.modules.forEach((m) => {
        if (m.publisher) {
          const key = String(m.publisher).toLowerCase();
          counts[key] = (counts[key] || 0) + 1;
        } else {
          legacyCount += 1;
        }
      });
      const list = Object.keys(counts)
        .sort((a, b) => {
          if (a === 'melodi') return -1;
          if (b === 'melodi') return 1;
          return a.localeCompare(b);
        })
        .map((key) => ({ key, label: key, count: counts[key] }));
      if (legacyCount > 0) {
        list.push({ key: '__none__', label: 'Sans namespace', count: legacyCount });
      }
      return list;
    },
    baseModulesCount() {
      return this.modules.filter((m) => (m.module_type || 'business') === 'base').length;
    },
    businessModulesCount() {
      return this.modules.filter((m) => (m.module_type || 'business') !== 'base').length;
    },
    filteredModules() {
      const q = (this.searchQuery || '').toLowerCase().trim();
      const st = this.filterStatus;
      const pub = this.filterPublisher;
      const mType = this.filterModuleType;
      return this.modules.filter((m) => {
        if (mType && (m.module_type || 'business') !== mType) return false;
        if (pub === '__none__' && m.publisher) return false;
        if (pub && pub !== '__none__' && String(m.publisher || '').toLowerCase() !== pub) return false;
        if (st === 'active' && !m.is_active) return false;
        if (st === 'inactive' && m.is_active) return false;
        if (st === 'ready' && (!m.readiness || !m.readiness.is_ready)) return false;
        if (st === 'attention' && (m.readiness && m.readiness.is_ready)) return false;
        if (q) {
          const nameMatch = (m.display_name || m.name || '').toLowerCase().includes(q);
          const slugMatch = (m.name || '').toLowerCase().includes(q);
          const pubMatch = (m.publisher || '').toLowerCase().includes(q);
          const shortMatch = (m.short_name || '').toLowerCase().includes(q);
          const descMatch = (m.description || '').toLowerCase().includes(q);
          const authorMatch = (m.author || '').toLowerCase().includes(q);
          return nameMatch || slugMatch || pubMatch || shortMatch || descMatch || authorMatch;
        }
        return true;
      });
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
    activeCount() {
      return this.modules.filter((m) => m.is_active).length;
    },
    inactiveCount() {
      return this.modules.filter((m) => !m.is_active).length;
    },
    readyCount() {
      return this.modules.filter((m) => m.readiness && m.readiness.is_ready).length;
    },
    attentionCount() {
      return this.modules.filter((m) => m.readiness && !m.readiness.is_ready).length;
    },
    isAnyActionInProgress() {
      return this.bulkProcessing || Object.keys(this.activeActions).length > 0;
    },
    activeDetail() {
      if (!this.selectedModuleDetail) return null;
      return this.modules.find((m) => m.name === this.selectedModuleDetail.name) || this.selectedModuleDetail;
    },
    activationMissingModules() {
      return (this.activationPlan && this.activationPlan.missing_modules) || [];
    },
    activationMissingPython() {
      return (this.activationPlan && this.activationPlan.missing_python) || [];
    },
    activationInactiveModules() {
      return (this.activationPlan && this.activationPlan.inactive_modules) || [];
    },
    activationOtherBlockers() {
      return (this.activationPlan && this.activationPlan.other_blockers) || [];
    },
    activationAllDepsInstalled() {
      if (!this.activationPlan || !this.activationPlan.summary) return false;
      return !!this.activationPlan.summary.all_dependencies_installed;
    },
    activationNeedsCascadeCheckbox() {
      return this.activationInactiveModules.length > 0;
    },
    canConfirmWizardActivation() {
      if (this.loadingActivationPlan || !this.activationPlan || !this.activationTarget) return false;
      if (this.installingDepModule || this.installingDepPython) return false;
      if (this.isBusy(this.activationTarget.name)) return false;
      if (!this.activationAllDepsInstalled) return false;
      if (this.activationNeedsCascadeCheckbox && !this.confirmAutoActivateDeps) return false;
      return true;
    },
  },

  methods: {
    setViewMode(mode) {
      this.viewMode = mode;
      try {
        localStorage.setItem('melodi_modules_view_mode', mode);
      } catch (e) {}
      setTimeout(drainEffects, 0);
      setTimeout(drainEffects, 50);
    },

    setDetailsTab(tab) {
      this.detailsTab = tab;
      setTimeout(drainEffects, 0);
      setTimeout(drainEffects, 50);
    },

    getModuleIcon(m) {
      if (!m) return '/static_base_icons?name=extension&fill=4f46e5';
      if (m.icon && typeof m.icon === 'string' && m.icon.trim()) return m.icon;
      const name = m.name || '';
      if (CLIENT_MODULE_ICONS[name]) return CLIENT_MODULE_ICONS[name];
      const infos = m.infos || {};
      if (infos.icon) {
        if (infos.icon.startsWith('http://') || infos.icon.startsWith('https://') || infos.icon.startsWith('/')) {
          return infos.icon;
        }
        if (infos.icon.startsWith('name=')) {
          return `/static_base_icons?${infos.icon}`;
        }
        return `/static_base_icons?name=${encodeURIComponent(infos.icon)}`;
      }
      return '/static_base_icons?name=extension&fill=4f46e5';
    },

    getPublisherLabel(m) {
      if (!m) return 'Non classé';
      if (m.publisher) return String(m.publisher).toLowerCase();
      return 'Non classé';
    },

    getPublisherBadgeClass(m) {
      const pub = (m && m.publisher) ? String(m.publisher).toLowerCase() : '';
      if (!pub) return 'module-publisher-badge--legacy';
      if (pub === 'melodi') return 'module-publisher-badge--melodi';
      return 'module-publisher-badge--partner';
    },

    goToMarketplace() {
      this.$router.push('/install');
    },

    goToUpdates() {
      this.$router.push('/updates');
    },

    goToVendor() {
      this.$router.push('/vendor');
    },

    goToRelations() {
      this.$router.push('/relations');
    },
    goToBackups() {
      this.$router.push('/backups');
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
      }, 5000);
    },

    removeToast(id) {
      this.toasts = this.toasts.filter((t) => t.id !== id);
    },

    isBusy(modName) {
      return !!this.activeActions[modName] || this.bulkProcessing;
    },

    actionLabel(modName) {
      const act = this.activeActions[modName];
      if (act === 'activating') return 'Activation...';
      if (act === 'cascade') return 'Cascade...';
      if (act === 'deactivating') return 'Désactivation...';
      if (act === 'uninstalling') return 'Suppression...';
      return '';
    },

    async refreshList() {
      this.refreshing = true;
      try {
        await this.$store.dispatch('fetchModules');
        setTimeout(drainEffects, 0);
        setTimeout(drainEffects, 50);
      } finally {
        this.refreshing = false;
      }
    },

    toggleSelectAll() {
      this.allSelected = !this.allSelected;
      if (this.allSelected) {
        this.selectedModules = this.filteredModules.filter((m) => !m.is_system).map((m) => m.name);
      } else {
        this.selectedModules = [];
      }
    },

    async handleToggle(m) {
      if (this.isBusy(m.name)) return;

      // Si on veut ACTIVER un module inactif et qu'il a des prérequis non prêts,
      // ouvrir l'assistant guidé d'activation (modules manquants, libs Python vendor, cascade).
      if (!m.is_active && m.readiness && !m.readiness.is_ready) {
        await this.openActivationWizard(m);
        return;
      }

      // Si prêt ou désactivation normale
      await this.toggleModule(m);
    },

    async openActivationWizard(m) {
      this.activationTarget = m;
      this.activationPlan = null;
      this.activationPlanError = null;
      this.confirmAutoActivateDeps = false;
      this.installingDepModule = null;
      this.installingDepPython = null;
      this.showActivationModal = true;
      setTimeout(drainEffects, 0);
      await this.refreshActivationPlan();
    },

    async refreshActivationPlan() {
      if (!this.activationTarget) return;
      this.loadingActivationPlan = true;
      this.activationPlanError = null;
      this.confirmAutoActivateDeps = false;
      try {
        const res = await this.$store.dispatch('fetchActivationPlan', this.activationTarget.name);
        if (res && res.success) {
          this.activationPlan = res.data;
        } else {
          this.activationPlanError = (res && res.error) || 'Impossible de vérifier les dépendances du module.';
        }
      } catch (e) {
        this.activationPlanError = e.message || 'Erreur réseau lors de l\'analyse des dépendances.';
      } finally {
        this.loadingActivationPlan = false;
        setTimeout(drainEffects, 0);
        setTimeout(drainEffects, 50);
      }
    },

    closeActivationWizard() {
      if (this.installingDepModule || this.installingDepPython) return;
      if (this.activationTarget && this.isBusy(this.activationTarget.name)) return;
      this.showActivationModal = false;
      this.activationTarget = null;
      this.activationPlan = null;
      this.activationPlanError = null;
      this.confirmAutoActivateDeps = false;
      setTimeout(drainEffects, 0);
    },

    async installMissingModuleDep(dep) {
      if (!dep || this.installingDepModule || this.installingDepPython) return;
      const hubMod = dep.hub_module || {};
      this.installingDepModule = dep.name;
      try {
        const res = await this.$store.dispatch('installDependencyFromHub', {
          moduleSlug: hubMod.slug || dep.name,
          downloadUrl: hubMod.download_url || '',
          signatureHash: hubMod.signature_hash || '',
        });
        if (res && res.success) {
          this.notify(res.message || `Module "${dep.name}" installé avec succès.`, 'success', 'Module installé');
          await this.refreshActivationPlan();
        } else {
          this.notify((res && res.error) || `Impossible d'installer le module "${dep.name}".`, 'danger', 'Échec d\'installation');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger', 'Erreur');
      } finally {
        this.installingDepModule = null;
        setTimeout(drainEffects, 50);
      }
    },

    async installMissingPythonDep(pdep) {
      if (!pdep || this.installingDepPython || this.installingDepModule) return;
      const key = `${pdep.module_name}:${pdep.package_name}`;
      this.installingDepPython = key;
      try {
        let res;
        if (pdep.conflict || pdep.recommended_mode === 'isolated') {
          res = await this.$store.dispatch('isolatePackage', {
            moduleName: pdep.module_name,
            packageSpec: pdep.raw || pdep.package_name,
            skipReload: true,
          });
        } else {
          res = await this.$store.dispatch('installPythonPackage', {
            packageSpec: pdep.raw || pdep.package_name,
            mode: 'shared',
            moduleName: pdep.module_name,
            skipReload: true,
          });
        }
        if (res && res.success) {
          this.notify(res.message || `Bibliothèque "${pdep.display_name || pdep.package_name}" installée dans le vendor.`, 'success', 'Dépendance Python prête');
          await this.refreshActivationPlan();
        } else {
          this.notify((res && res.error) || `Échec de l'installation de "${pdep.display_name || pdep.package_name}".`, 'danger', 'Échec Vendor');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger', 'Erreur');
      } finally {
        this.installingDepPython = null;
        setTimeout(drainEffects, 50);
      }
    },

    async confirmActivationFromWizard() {
      if (!this.canConfirmWizardActivation || !this.activationTarget) return;
      const target = this.activationTarget;
      const needsCascade = this.activationNeedsCascadeCheckbox;
      if (needsCascade) {
        await this.executeCascadeActivate(target);
      } else {
        await this.toggleModule(target);
      }
    },

    goToInstallManual() {
      this.showActivationModal = false;
      this.$router.push('/install');
    },

    async installPythonDepInDetails(pdep) {
      if (!this.selectedModuleDetail || !pdep || this.installingPackage) return;
      const modName = this.selectedModuleDetail.name;
      this.installingPackage = pdep.package_name;
      try {
        const res = await this.$store.dispatch('installPythonPackage', {
          packageSpec: pdep.raw || pdep.package_name,
          mode: 'shared',
          moduleName: modName,
          skipReload: true,
        });
        if (res && res.success) {
          this.notify(res.message || `Bibliothèque "${pdep.display_name || pdep.package_name}" installée dans /vendor/.`, 'success', 'Vendor mis à jour');
        } else {
          this.notify((res && res.error) || `Échec de l'installation de "${pdep.package_name}".`, 'danger', 'Échec Vendor');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger', 'Erreur');
      } finally {
        this.installingPackage = null;
        setTimeout(drainEffects, 50);
      }
    },

    async executeCascadeActivate(m) {
      const modDisplayName = m.display_name || m.name;
      this.activeActions = { ...this.activeActions, [m.name]: 'cascade' };

      try {
        const res = await this.$store.dispatch('activateCascade', m.name);
        if (res && res.success) {
          const count = res.activated ? res.activated.length : 1;
          this.notify(`Le module "${modDisplayName}" et ses dépendances (${count}) ont été activés avec succès.`, 'success', 'Activation en cascade réussie');
        } else {
          this.notify(res.error || 'Erreur lors de l\'activation en cascade', 'danger', 'Échec');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger');
      } finally {
        const next = { ...this.activeActions };
        delete next[m.name];
        this.activeActions = next;
        setTimeout(drainEffects, 50);
      }
    },

    async toggleModule(m) {
      if (this.isBusy(m.name)) return;
      const willActivate = !m.is_active;
      const actionKey = willActivate ? 'activating' : 'deactivating';
      const modDisplayName = m.display_name || m.name;

      this.activeActions = { ...this.activeActions, [m.name]: actionKey };

      try {
        let result;
        if (willActivate) {
          result = await this.$store.dispatch('toggleModule', m.name);
        } else {
          result = await this.$store.dispatch('disableModule', m.name);
        }

        if (result && result.success) {
          m.is_active = willActivate;
          const pastVerb = willActivate ? 'activé' : 'désactivé';
          this.notify(`Le module "${modDisplayName}" a été ${pastVerb} avec succès.`, 'success', 'Opération terminée');
          if (this.selectedModuleDetail && this.selectedModuleDetail.name === m.name) {
            this.selectedModuleDetail.is_active = willActivate;
          }
        } else {
          const err = (result && result.error) || this.$store.state.error || 'Erreur lors de l\'opération';
          this.notify(err, 'danger', 'Échec de l\'opération');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau inattendue', 'danger', 'Erreur');
      } finally {
        const next = { ...this.activeActions };
        delete next[m.name];
        this.activeActions = next;
        setTimeout(drainEffects, 0);
        setTimeout(drainEffects, 50);
      }
    },

    async deleteModule(m) {
      if (this.isBusy(m.name)) return;
      const modDisplayName = m.display_name || m.name;

      if (!confirm(`Confirmez-vous la désinstallation définitive du module "${modDisplayName}" ? Ses fichiers seront supprimés.`)) {
        return;
      }

      this.activeActions = { ...this.activeActions, [m.name]: 'uninstalling' };

      try {
        const result = await this.$store.dispatch('removeModule', m.name);
        if (result && result.success) {
          this.notify(`Le module "${modDisplayName}" a été désinstallé avec succès.`, 'success', 'Module supprimé');
          if (this.showDetailsModal && this.selectedModuleDetail && this.selectedModuleDetail.name === m.name) {
            this.showDetailsModal = false;
          }
          this.selectedModules = this.selectedModules.filter((name) => name !== m.name);
        } else {
          const err = (result && result.error) || this.$store.state.error || 'Erreur lors de la suppression';
          this.notify(err, 'danger', 'Échec de désinstallation');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau inattendue', 'danger', 'Erreur');
      } finally {
        const next = { ...this.activeActions };
        delete next[m.name];
        this.activeActions = next;
        setTimeout(drainEffects, 0);
        setTimeout(drainEffects, 50);
      }
    },

    async isolatePackage(dep) {
      if (!this.selectedModuleDetail) return;
      const modName = this.selectedModuleDetail.name;
      this.isolatingPackage = dep.package_name;

      try {
        const res = await this.$store.dispatch('isolatePackage', {
          moduleName: modName,
          packageSpec: dep.raw,
        });
        if (res && res.success) {
          this.notify(res.message, 'success', 'Isolation effectuée');
        } else {
          this.notify(res.error || 'Échec de l\'isolation', 'danger');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger');
      } finally {
        this.isolatingPackage = null;
        setTimeout(drainEffects, 50);
      }
    },

    async unisolatePackage(dep) {
      if (!this.selectedModuleDetail) return;
      const modName = this.selectedModuleDetail.name;
      this.unisolatingPackage = dep.package_name;

      try {
        const res = await this.$store.dispatch('unisolatePackage', {
          moduleName: modName,
          packageName: dep.package_name,
        });
        if (res && res.success) {
          this.notify(res.message, 'success', 'Isolation révoquée');
        } else {
          this.notify(res.error || 'Échec de la suppression de l\'isolation', 'danger');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger');
      } finally {
        this.unisolatingPackage = null;
        setTimeout(drainEffects, 50);
      }
    },

    async activateSingleDep(depName) {
      try {
        const res = await this.$store.dispatch('toggleModule', depName);
        if (res && res.success) {
          this.notify(`Dépendance "${depName}" activée avec succès.`, 'success');
        } else {
          this.notify(res.error || `Impossible d'activer "${depName}"`, 'danger');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau', 'danger');
      } finally {
        setTimeout(drainEffects, 50);
      }
    },

    async executeBulk(action) {
      if (this.selectedModules.length === 0 || this.bulkProcessing) return;
      const actionLabelFr = action === 'enable' ? 'activer' : (action === 'disable' ? 'désactiver' : 'désinstaller');
      const count = this.selectedModules.length;

      if (!confirm(`Confirmez-vous vouloir ${actionLabelFr} ${count} module(s) sélectionné(s) ?`)) {
        return;
      }

      this.bulkProcessing = true;
      this.bulkActionType = action;

      const mappedAction = action === 'enable' ? 'activating' : (action === 'disable' ? 'deactivating' : 'uninstalling');
      const busyMap = { ...this.activeActions };
      this.selectedModules.forEach((modName) => {
        busyMap[modName] = mappedAction;
      });
      this.activeActions = busyMap;

      try {
        const res = await this.$store.dispatch('bulkAction', {
          action: action,
          modules: [...this.selectedModules],
        });

        if (res && res.success) {
          this.notify(`Action groupée terminée : ${count} module(s) traité(s) avec succès.`, 'success', 'Traitement groupé terminé');
          this.selectedModules = [];
          this.allSelected = false;
          if (!res.restarting) {
            await this.$store.dispatch('fetchModules');
          }
        } else {
          const err = (res && (res.error || (res.data && res.data.error))) || 'Erreur lors du traitement groupé';
          this.notify(err, 'danger', 'Échec de l\'action groupée');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur réseau lors de l\'action groupée', 'danger', 'Erreur');
      } finally {
        this.bulkProcessing = false;
        this.bulkActionType = null;
        this.activeActions = {};
        setTimeout(drainEffects, 0);
        setTimeout(drainEffects, 50);
      }
    },

    openDetails(m, initialTab = 'general') {
      this.selectedModuleDetail = m;
      this.detailsTab = initialTab;
      this.showDetailsModal = true;
      setTimeout(drainEffects, 0);
      setTimeout(drainEffects, 50);
    },

    closeDetails() {
      this.showDetailsModal = false;
      this.selectedModuleDetail = null;
      this.detailsTab = 'general';
      setTimeout(drainEffects, 0);
    },
  },

  mounted() {
    this.$store.dispatch('fetchModules').then(() => {
      setTimeout(drainEffects, 0);
      setTimeout(drainEffects, 50);
      setTimeout(drainEffects, 150);
    });
  },

  hooks: {
    mounted() {
      this.$store.dispatch('fetchModules').then(() => {
        setTimeout(drainEffects, 0);
        setTimeout(drainEffects, 50);
        setTimeout(drainEffects, 150);
      });
    },
  },

  template: { el: '#tpl-modules-installed' },
};
