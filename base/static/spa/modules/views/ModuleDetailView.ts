// @ts-nocheck

export const ModuleDetailView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-module-detail' },

  data() {
    return {
      moduleName: '',
      mod: null,
      loading: true,
      error: null,
      actionBusy: false,
      activeTab: 'general', // 'general' | 'modules' | 'python'
    };
  },

  computed: {
    moduleDeps() {
      return (this.mod && Array.isArray(this.mod.module_dependencies)) ? this.mod.module_dependencies : [];
    },
    pythonDeps() {
      return (this.mod && Array.isArray(this.mod.python_dependencies)) ? this.mod.python_dependencies : [];
    },
    readinessStatus() {
      return (this.mod && this.mod.readiness && this.mod.readiness.status) || 'ready';
    },
    blockers() {
      return (this.mod && this.mod.readiness && Array.isArray(this.mod.readiness.blockers))
        ? this.mod.readiness.blockers
        : [];
    },
    warnings() {
      return (this.mod && this.mod.readiness && Array.isArray(this.mod.readiness.warnings))
        ? this.mod.readiness.warnings
        : [];
    },
  },

  methods: {
    resolveModuleName() {
      if (this.$router) {
        const p = typeof this.$router.params === 'function' ? this.$router.params() : (this.$router.params || {});
        if (p && p.name) return decodeURIComponent(p.name);
      }
      if (this.$route && this.$route.params && this.$route.params.name) {
        return decodeURIComponent(this.$route.params.name);
      }
      const path = (this.$router && typeof this.$router.currentRoute === 'function')
        ? this.$router.currentRoute()
        : (window.location.hash || '');
      const match = String(path || '').match(/(?:#|\/)?(?:detail|view)\/([^/?#]+)/i);
      return match && match[1] ? decodeURIComponent(match[1]) : '';
    },

    goBack() {
      this.$router.push('/list');
    },

    goToModule(depName) {
      if (!depName) return;
      this.$router.push(`/detail/${encodeURIComponent(depName)}`);
      this.loadDetail(depName);
    },

    setTab(tab) {
      this.activeTab = tab;
    },

    async loadDetail(explicitName) {
      this.loading = true;
      this.error = null;
      const target = explicitName || this.resolveModuleName();
      this.moduleName = target;
      try {
        let list = (this.$store && this.$store.state && this.$store.state.modules) || [];
        if (list.length === 0 && this.$store) {
          list = await this.$store.dispatch('fetchModules');
        }
        const found = (list || []).find(
          (m) => String(m.name || '').toLowerCase() === String(target || '').toLowerCase()
        ) || null;
        this.mod = found;
      } catch (e) {
        this.error = (e && e.message) || 'Impossible de charger les détails du module.';
      } finally {
        this.loading = false;
      }
    },

    async toggleActivation() {
      if (!this.mod || this.mod.is_system || this.actionBusy) return;
      this.actionBusy = true;
      try {
        if (this.mod.is_active) {
          await this.$store.dispatch('deactivateModule', this.mod.name);
        } else {
          await this.$store.dispatch('toggleModule', this.mod.name);
        }
      } finally {
        this.actionBusy = false;
      }
    },
  },

  mounted() {
    this.loadDetail();
  },

  hooks: {
    mounted() {
      this.loadDetail();
    },
  },
};
