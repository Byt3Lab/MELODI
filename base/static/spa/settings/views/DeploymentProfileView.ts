// @ts-nocheck
function iconUrl(name: string, fill = '#475569') {
  if (typeof window._url === 'function') {
    const u = window._url('icons', { name, fill });
    if (u) return u;
  }
  return `/static_base_icons?name=${encodeURIComponent(name)}&fill=${encodeURIComponent(fill)}`;
}

export const DeploymentProfileView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-deployment-profile' },
  data() {
    return {
      selectedProfile: 'basic',
      restartSyncMode: 'redis_pubsub',
      validating: false,
      saving: false,
    };
  },
  computed: {
    deploymentState() {
      return this.$store.state.deploymentProfile || {};
    },
    profiles() {
      return this.deploymentState.profiles || [];
    },
    activeProfile() {
      return this.deploymentState.active_profile || 'basic';
    },
    lockedByEnv() {
      return !!this.deploymentState.locked_by_env;
    },
    lockedByHosting() {
      const hp = this.$store.state.hostingPolicy || this.deploymentState.hosting || {};
      return !!(this.deploymentState.locked_by_hosting || (hp.enabled && hp.locks && hp.locks.deployment_profile));
    },
    hostingProvider() {
      const hp = this.$store.state.hostingPolicy || this.deploymentState.hosting || {};
      return hp.provider || { name: 'Votre hébergeur', support_url: '', message: '' };
    },
    validationReport() {
      return this.$store.state.deploymentValidation || this.deploymentState.validation || null;
    },
    checks() {
      return (this.validationReport && this.validationReport.checks) || [];
    },
    isTargetValid() {
      return !!(this.validationReport && this.validationReport.is_valid);
    },
    canApply() {
      if (this.lockedByEnv || this.lockedByHosting || this.saving || this.validating) return false;
      if (!this.isTargetValid) return false;
      const currentSync = this.deploymentState.restart_sync_mode || 'local';
      if (this.selectedProfile === this.activeProfile) {
        if (this.selectedProfile === 'advanced' && this.restartSyncMode !== currentSync) {
          return true;
        }
        return false;
      }
      return true;
    },
    selectedProfileSpec() {
      return this.profiles.find((p) => p.id === this.selectedProfile) || null;
    },
  },
  methods: {
    icon(name: string, fill = '#475569') {
      return iconUrl(name, fill);
    },
    async loadData() {
      const data = await this.$store.dispatch('fetchDeploymentProfile');
      if (data) {
        this.selectedProfile = data.active_profile || 'basic';
        this.restartSyncMode =
          data.restart_sync_mode && data.restart_sync_mode !== 'local'
            ? data.restart_sync_mode
            : 'redis_pubsub';
      }
    },
    async selectProfile(profileId: string) {
      this.selectedProfile = profileId;
      await this.runValidation();
    },
    async onRestartSyncChange() {
      await this.runValidation();
    },
    async runValidation() {
      this.validating = true;
      try {
        await this.$store.dispatch('validateDeploymentProfile', {
          profile: this.selectedProfile,
          restart_sync_mode: this.selectedProfile === 'advanced' ? this.restartSyncMode : undefined,
          check_live: true,
        });
      } finally {
        this.validating = false;
      }
    },
    async applyProfile() {
      if (!this.canApply) return;
      this.saving = true;
      try {
        const ok = await this.$store.dispatch('saveDeploymentProfile', {
          profile: this.selectedProfile,
          restart_sync_mode: this.selectedProfile === 'advanced' ? this.restartSyncMode : undefined,
        });
        if (ok) {
          await this.$store.dispatch('fetchSettings');
        }
      } finally {
        this.saving = false;
      }
    },
    goToRemediation(route: string) {
      if (!route) return;
      window.location.hash = route;
    },
    checkIcon(check: any) {
      if (check.passed) return this.icon('check_circle', '#16a34a');
      if (check.severity === 'warning') return this.icon('warning', '#d97706');
      return this.icon('cancel', '#dc2626');
    },
    checkBadgeClass(check: any) {
      if (check.passed) return 'ds-badge-success';
      if (check.severity === 'warning') return 'ds-badge-warning';
      return 'ds-badge-danger';
    },
    checkStatusLabel(check: any) {
      if (check.passed) return 'Conforme';
      if (check.severity === 'warning') return 'Recommandé';
      return 'Bloquant';
    },
  },
  mounted() {
    this.loadData();
  },
};
