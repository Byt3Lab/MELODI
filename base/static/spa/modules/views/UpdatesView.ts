// @ts-nocheck
import calculateSHA256 from '/static/base/utils/calculateSHA256.js';
import PingSever from '/static/base/utils/ping_server.js';

export const UpdatesView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      checking: false,
      updatingTarget: null,
      backupBeforeUpdate: true,
      modulesUpdates: [],
      hubError: null,
      toasts: [],

      // Hub Server Configuration
      hubUrl: 'https://melodi.byt3lab.com',
      defaultHubUrl: 'https://melodi.byt3lab.com',
      hubUrlInput: 'https://melodi.byt3lab.com',
      showHubConfig: false,
      savingHubConfig: false,
      hubConfigFeedback: null,

      // Manual Module ZIP Upload
      selectedModuleSlug: '',
      uploadFile: null,
      uploadDragOver: false,
      uploadHash: '',
      uploadAllowBackup: true,
      uploadAllowUpgrade: false,
      uploadingZip: false,
      uploadLogs: [],
    };
  },

  computed: {
    installedUpdatableModules() {
      const list = (this.$store && this.$store.state && this.$store.state.modules) || [];
      return list.filter((m) => m && m.name && !m.is_system);
    },
    uploadLogText() {
      return this.uploadLogs.join('\n');
    },
  },

  methods: {
    goBack() {
      this.$router.push('/list');
    },

    notify(message, type = 'success', title = null) {
      const defaultTitle =
        type === 'success'
          ? 'Opération réussie'
          : type === 'danger'
          ? 'Erreur'
          : type === 'warning'
          ? 'Attention'
          : 'Information';
      const toast = {
        id: Date.now() + Math.random(),
        type,
        title: title || defaultTitle,
        message,
      };
      this.toasts = [...this.toasts, toast];

      setTimeout(() => {
        this.removeToast(toast.id);
      }, 4500);
    },

    removeToast(id) {
      this.toasts = this.toasts.filter((t) => t.id !== id);
    },

    appendUploadLog(msg, status = 'info') {
      const time = new Date().toLocaleTimeString();
      let prefix = '  ';
      if (status === 'error') prefix = '✖ ';
      else if (status === 'success') prefix = '✔ ';
      else if (status === 'process') prefix = '➤ ';
      this.uploadLogs = [...this.uploadLogs, `[${time}] ${prefix}${msg}`];
    },

    async loadHubConfig() {
      try {
        const res = await window.melodi.api.get('/api/base/hub/config', {
          cache: { strategy: 'network-only' },
          notifyOnError: false,
        });
        if (res && res.hub_url) {
          this.hubUrl = res.hub_url;
          this.hubUrlInput = res.hub_url;
        }
        if (res && res.default_hub_url) {
          this.defaultHubUrl = res.default_hub_url;
        }
      } catch (e) {
        // Fallback silencieux sur l'URL par défaut
      }
    },

    toggleHubConfig() {
      this.showHubConfig = !this.showHubConfig;
      if (this.showHubConfig) {
        this.hubUrlInput = this.hubUrl;
        this.hubConfigFeedback = null;
      }
    },

    resetHubUrlDefault() {
      this.hubUrlInput = this.defaultHubUrl;
    },

    async saveHubConfig() {
      const trimmed = (this.hubUrlInput || '').trim();
      if (!trimmed) {
        this.hubConfigFeedback = {
          type: 'danger',
          message: "L'URL du serveur Hub est obligatoire.",
        };
        return;
      }

      this.savingHubConfig = true;
      this.hubConfigFeedback = null;
      try {
        const res = await window.melodi.api.post(
          '/api/base/hub/config',
          { hub_url: trimmed },
          { notifyOnError: false }
        );
        if (res && res.hub_url) {
          this.hubUrl = res.hub_url;
          this.hubUrlInput = res.hub_url;
        }
        if (res && res.connection_error) {
          this.hubConfigFeedback = {
            type: 'warning',
            message: `${res.message || 'URL enregistrée.'} (${res.connection_error})`,
          };
          this.notify(this.hubConfigFeedback.message, 'warning', 'Serveur Hub');
        } else {
          this.hubConfigFeedback = {
            type: 'success',
            message: (res && res.message) || `Serveur Hub mis à jour : ${this.hubUrl}`,
          };
          this.notify(this.hubConfigFeedback.message, 'success', 'Serveur Hub');
          await this.checkUpdates();
        }
      } catch (err) {
        const msg = (err && err.data && err.data.error) || (err && err.message) || 'Impossible de sauvegarder le serveur Hub.';
        this.hubConfigFeedback = { type: 'danger', message: msg };
        this.notify(msg, 'danger', 'Serveur Hub');
      } finally {
        this.savingHubConfig = false;
      }
    },

    async checkUpdates() {
      this.checking = true;
      this.hubError = null;
      try {
        const res = await window.melodi.api.get('/api/base/modules/updates', {
          cache: { strategy: 'network-only' },
          notifyOnError: false,
        });
        if (res) {
          if (res.hub_url) {
            this.hubUrl = res.hub_url;
            if (!this.showHubConfig) this.hubUrlInput = res.hub_url;
          }
          const mods = res.modules || (res.data && res.data.modules) || [];
          this.modulesUpdates = Array.isArray(mods) ? mods : [];

          if (res.success === false && res.error) {
            this.hubError = res.error;
            this.notify(res.error, 'warning', 'Connexion Hub');
          } else {
            this.notify(
              this.modulesUpdates.length > 0
                ? `${this.modulesUpdates.length} mise(s) à jour de module disponible(s).`
                : 'Vérification terminée. Tous vos modules sont à jour.',
              'info',
              'Mises à jour Modules'
            );
          }
        }
      } catch (e) {
        const msg = (e && e.message) || 'Erreur lors de la vérification des mises à jour';
        this.hubError = msg;
        this.notify(msg, 'danger', 'Erreur');
      } finally {
        this.checking = false;
      }
    },

    async runUpdate(up) {
      const target = typeof up === 'string' ? up : up.module_slug || up.module || up.name;
      const downloadUrl = typeof up === 'object' ? up.download_url : '';
      const moduleHash = typeof up === 'object' ? up.signature_hash || '' : '';
      if (!downloadUrl) {
        this.notify(`URL de téléchargement manquante pour ${target}.`, 'danger', 'Erreur');
        return;
      }
      if (!confirm(`Lancer la mise à jour de ${target} depuis le Hub ?`)) return;
      this.updatingTarget = target;
      try {
        const res = await window.melodi.api.post(
          '/api/base/hub/install-remote-module',
          {
            download_url: downloadUrl,
            module_hash: moduleHash,
            allow_update: true,
            allow_upgrade: true,
            allow_backup: this.backupBeforeUpdate,
          },
          { notifyOnError: false, timeout: 120000 }
        );
        if (res && (res.success || res.message)) {
          this.notify(res.message || `Le module ${target} a été mis à jour avec succès.`, 'success', 'Mise à jour terminée');
          if (this.$store) await this.$store.dispatch('fetchModules');
          await this.checkUpdates();
        } else {
          this.notify((res && res.error) || `Échec de la mise à jour de ${target}.`, 'danger', 'Erreur');
        }
      } catch (e) {
        const msg = (e && e.data && e.data.error) || (e && e.message) || 'Erreur lors de la mise à jour';
        this.notify(msg, 'danger', 'Erreur');
      } finally {
        this.updatingTarget = null;
      }
    },

    triggerModuleZipPicker() {
      if (this.uploadingZip) return;
      const el = document.getElementById('moduleUpdateZipInput');
      if (el) el.click();
    },

    onUploadFileChange(event) {
      const files = event && event.target && event.target.files;
      if (files && files.length > 0) {
        this.setUploadFile(files[0]);
      }
    },

    onUploadFileDrop(event) {
      event.preventDefault();
      this.uploadDragOver = false;
      if (this.uploadingZip) return;
      const files = event.dataTransfer && event.dataTransfer.files;
      if (files && files.length > 0) {
        this.setUploadFile(files[0]);
      }
    },

    setUploadFile(file) {
      if (!file) return;
      if (!file.name.toLowerCase().endsWith('.zip')) {
        this.notify(`Fichier rejeté (${file.name}) : veuillez fournir une archive .zip.`, 'warning', 'Format invalide');
        return;
      }
      this.uploadFile = file;
      this.appendUploadLog(`Archive sélectionnée : ${file.name} (${(file.size / 1024).toFixed(1)} Ko).`, 'info');
    },

    clearUploadFile() {
      this.uploadFile = null;
      const el = document.getElementById('moduleUpdateZipInput');
      if (el) el.value = '';
    },

    async submitManualModuleUpdate() {
      if (!this.uploadFile) {
        this.notify('Veuillez sélectionner une archive .zip de module.', 'warning', 'Archive manquante');
        return;
      }

      this.uploadingZip = true;
      this.uploadLogs = [];
      const targetLabel = this.selectedModuleSlug || 'auto-détection (infos.json)';
      this.appendUploadLog(`Préparation de la mise à jour : ${this.uploadFile.name} [${targetLabel}]...`, 'process');

      const formData = new FormData();
      formData.append('file', this.uploadFile);
      formData.append('allow_backup', this.uploadAllowBackup ? 'true' : 'false');
      formData.append('allow_upgrade', this.uploadAllowUpgrade ? 'true' : 'false');
      if (this.selectedModuleSlug) {
        formData.append('module_name', this.selectedModuleSlug);
      }

      const expectedHash = (this.uploadHash || '').trim();
      if (expectedHash) {
        this.appendUploadLog("Vérification de l'empreinte SHA-256...", 'process');
        try {
          const calculated = await calculateSHA256(this.uploadFile);
          if (calculated.toLowerCase() !== expectedHash.toLowerCase()) {
            const errMsg = `Signature SHA-256 invalide (calculée : ${calculated.substring(0, 16)}...).`;
            this.appendUploadLog(errMsg, 'error');
            this.notify(errMsg, 'danger', 'Intégrité invalide');
            this.uploadingZip = false;
            return;
          }
          this.appendUploadLog('Signature SHA-256 vérifiée avec succès.', 'success');
          formData.append('module_hash', expectedHash);
        } catch (err) {
          this.appendUploadLog("Erreur lors du calcul de l'empreinte SHA-256.", 'error');
          this.notify("Erreur lors du calcul de l'empreinte SHA-256.", 'danger', 'Erreur');
          this.uploadingZip = false;
          return;
        }
      }

      this.appendUploadLog("Envoi de l'archive vers le serveur...", 'process');

      try {
        const res = await window.melodi.api.upload('/api/base/update-module', formData, {
          notifyOnError: false,
          timeout: 120000,
        });

        if (res && (res.success || res.message)) {
          const okMsg = res.message || 'Module mis à jour avec succès.';
          this.appendUploadLog(okMsg, 'success');
          this.appendUploadLog("Rechargement de l'application en cours...", 'process');
          this.notify(okMsg, 'success', 'Mise à jour réussie');

          const pinger = new PingSever({
            message: "Mise à jour du module effectuée. Rechargement de l'application...",
          });
          pinger.ping(
            async () => {
              this.clearUploadFile();
              this.uploadHash = '';
              this.uploadingZip = false;
              if (this.$store) await this.$store.dispatch('fetchModules');
              await this.checkUpdates();
            },
            () => window.location.reload()
          );
        } else {
          const errMsg = (res && (res.error || res.message)) || 'Échec de la mise à jour du module.';
          this.appendUploadLog(errMsg, 'error');
          this.notify(errMsg, 'danger', 'Échec');
          this.uploadingZip = false;
        }
      } catch (err) {
        const errMsg = (err && err.data && err.data.error) || (err && err.message) || 'Erreur système lors du téléversement.';
        this.appendUploadLog(errMsg, 'error');
        this.notify(errMsg, 'danger', 'Erreur');
        this.uploadingZip = false;
      }
    },
  },

  async mounted() {
    if (this.$store && (!this.$store.state.modules || this.$store.state.modules.length === 0)) {
      this.$store.dispatch('fetchModules');
    }
    await this.loadHubConfig();
    await this.checkUpdates();
  },

  template: { el: '#tpl-modules-updates' },
};
