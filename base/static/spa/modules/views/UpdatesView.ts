// @ts-nocheck
export const UpdatesView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      checking: false,
      updatingTarget: null,
      backupBeforeUpdate: true,
      coreInfo: { current_version: '2.0.0', latest_version: '2.0.0', is_up_to_date: true, release_notes: '' },
      modulesUpdates: [],
      toasts: [],
    };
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

    async checkUpdates() {
      this.checking = true;
      try {
        const res = await window.melodi.api.get('/api/base/modules/updates');
        if (res) {
          const core = res.core || (res.data && res.data.core);
          const mods = res.modules || (res.data && res.data.modules);
          if (core) this.coreInfo = core;
          if (mods) this.modulesUpdates = mods;
          if (res.success === false && res.error) {
            this.notify(res.error, 'warning', 'Connexion Hub');
          } else {
            this.notify('Vérification terminée. Vos modules sont synchronisés avec le Hub.', 'info', 'Mises à jour');
          }
        }
      } catch (e) {
        this.notify('Erreur lors de la vérification des mises à jour', 'danger', 'Erreur');
      } finally {
        this.checking = false;
      }
    },

    async runCoreUpdate() {
      if (this.coreInfo.is_docker) {
        this.notify('La mise à jour du Core est désactivée sous Docker. Utilisez MELODI Launcher.', 'warning', 'Docker');
        return;
      }
      if (!this.coreInfo.download_url) {
        this.notify('Aucune URL de téléchargement disponible pour le Core.', 'danger', 'Erreur');
        return;
      }
      if (!confirm(`Mettre à jour le Core MELODI vers la version v${this.coreInfo.latest_version} ?`)) return;
      this.updatingTarget = 'core';
      try {
        const res = await window.melodi.api.post('/api/base/hub/update-remote-core', {
          download_url: this.coreInfo.download_url,
          module_hash: this.coreInfo.signature_hash || '',
          allow_upgrade: true,
          allow_backup: this.backupBeforeUpdate,
        });
        if (res && (res.success || res.message)) {
          this.notify(res.message || 'Core mis à jour avec succès.', 'success', 'Mise à jour Core');
          await this.checkUpdates();
        } else {
          this.notify((res && res.error) || 'Échec de la mise à jour du Core.', 'danger', 'Erreur');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur lors de la mise à jour du Core', 'danger', 'Erreur');
      } finally {
        this.updatingTarget = null;
      }
    },

    async runUpdate(up) {
      const target = typeof up === 'string' ? up : (up.module_slug || up.module || up.name);
      const downloadUrl = typeof up === 'object' ? up.download_url : '';
      const moduleHash = typeof up === 'object' ? (up.signature_hash || '') : '';
      if (!downloadUrl) {
        this.notify(`URL de téléchargement manquante pour ${target}.`, 'danger', 'Erreur');
        return;
      }
      if (!confirm(`Lancer la mise à jour de ${target} ? Une sauvegarde sera créée au préalable.`)) return;
      this.updatingTarget = target;
      try {
        const res = await window.melodi.api.post('/api/base/hub/install-remote-module', {
          download_url: downloadUrl,
          module_hash: moduleHash,
          allow_update: true,
          allow_upgrade: true,
          allow_backup: this.backupBeforeUpdate,
        });
        if (res && (res.success || res.message)) {
          this.notify(res.message || `Le module ${target} a été mis à jour avec succès.`, 'success', 'Mise à jour terminée');
          await this.checkUpdates();
        } else {
          this.notify((res && res.error) || `Échec de la mise à jour de ${target}.`, 'danger', 'Erreur');
        }
      } catch (e) {
        this.notify(e.message || 'Erreur lors de la mise à jour', 'danger', 'Erreur');
      } finally {
        this.updatingTarget = null;
      }
    },
  },

  mounted() {
    this.checkUpdates();
  },

  template: { el: '#tpl-modules-updates' },
};
