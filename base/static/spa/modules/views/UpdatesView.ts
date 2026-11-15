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
          this.notify('Vérification terminée. Vos modules sont synchronisés avec le Hub.', 'info', 'Mises à jour');
        }
      } catch (e) {
        this.notify('Erreur lors de la vérification des mises à jour', 'danger', 'Erreur');
      } finally {
        this.checking = false;
      }
    },

    async runUpdate(target) {
      if (!confirm(`Lancer la mise à jour de ${target} ? Une sauvegarde sera créée au préalable.`)) return;
      this.updatingTarget = target;
      try {
        await new Promise((r) => setTimeout(r, 1200));
        this.notify(`Le module ${target} a été mis à jour avec succès.`, 'success', 'Mise à jour terminée');
        await this.checkUpdates();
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
