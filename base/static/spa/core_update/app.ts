// @ts-nocheck
import { createApp } from '/static/base/melodiJS/index.js';
import calculateSHA256 from '/static/base/utils/calculateSHA256.js';
import PingSever from '/static/base/utils/ping_server.js';

function compareSemver(a, b) {
  const pa = String(a || '0').replace(/^v/i, '').split(/[.\-+]/).slice(0, 3).map((x) => parseInt(x, 10) || 0);
  const pb = String(b || '0').replace(/^v/i, '').split(/[.\-+]/).slice(0, 3).map((x) => parseInt(x, 10) || 0);
  for (let i = 0; i < 3; i++) {
    if ((pa[i] || 0) > (pb[i] || 0)) return 1;
    if ((pa[i] || 0) < (pb[i] || 0)) return -1;
  }
  return 0;
}

function startCoreUpdateApp() {
  const mountEl = document.getElementById('core-update-app');
  if (!mountEl) return;

  const currentVersion = mountEl.dataset.currentVersion || '0.1.0';
  let rawSelectedFile = null;
  const targetPlatform = mountEl.dataset.targetPlatform || 'linux';
  const systemPlatform = mountEl.dataset.systemPlatform || 'Linux';
  const platformArch = mountEl.dataset.platformArch || 'x86_64';
  const initialHubUrl = mountEl.dataset.hubUrl || 'https://melodi.byt3lab.com';
  const defaultHubUrl = mountEl.dataset.defaultHubUrl || 'https://melodi.byt3lab.com';
  const isDocker = mountEl.dataset.isDocker === 'true';

  const app = createApp({
    delimiters: ['[[', ']]'],
    data() {
      const initLogs = [
        `[${new Date().toLocaleTimeString()}] Console de mise à jour initialisée (${isDocker ? 'Docker' : systemPlatform}).`,
      ];
      if (isDocker) {
        initLogs.push('[INFO] Environnement Docker actif (platform=docker).');
        initLogs.push('[VERROU] La mise à jour directe du Core via cette interface est désactivée.');
        initLogs.push('[ACTION] Utilisez MELODI Launcher pour mettre à jour MELODI et relancer le conteneur.');
      } else {
        initLogs.push("En attente d'instruction...");
      }

      return {
        currentVersion,
        targetPlatform,
        systemPlatform,
        platformArch,
        isDocker,

        // Hub configuration
        hubUrl: initialHubUrl,
        defaultHubUrl,
        hubUrlInput: initialHubUrl,
        showHubConfig: window.location.hash === '#hub-config',
        savingHubConfig: false,
        hubConfigFeedback: null, // { type: 'success' | 'warning' | 'danger', message: string }

        // Hub Core Check
        selectedPlatform: targetPlatform || 'all',
        checkingHub: false,
        hubStatus: 'idle', // 'idle' | 'up_to_date' | 'update_available' | 'error'
        hubStatusTitle: '',
        hubStatusDesc: '',
        releases: [],
        selectedReleaseVersion: '',
        applyingRemote: false,

        // Manual ZIP Upload
        selectedFile: null,
        dragOver: false,
        manualHash: '',
        allowBackup: true,
        allowUpgrade: false,
        uploadingZip: false,

        // Terminal logs
        logs: initLogs,
      };
    },

    computed: {
      selectedRelease() {
        if (!this.releases || !this.releases.length) return null;
        return this.releases.find((r) => r.version === this.selectedReleaseVersion) || this.releases[0];
      },
      selectedReleaseNotes() {
        const rel = this.selectedRelease;
        return rel && rel.description ? String(rel.description).trim() : '';
      },
      terminalText() {
        return this.logs.join('\n');
      },
      platformBadgeLabel() {
        if (this.isDocker) return `Docker (${this.platformArch})`;
        if (this.targetPlatform === 'windows') return `Windows (${this.platformArch})`;
        if (this.targetPlatform === 'mac') return `macOS (${this.platformArch})`;
        return `Linux (${this.platformArch})`;
      },
    },

    methods: {
      logMsg(msg, status = 'info') {
        const time = new Date().toLocaleTimeString();
        let prefix = '  ';
        if (status === 'error') prefix = '✖ ';
        else if (status === 'success') prefix = '✔ ';
        else if (status === 'process') prefix = '➤ ';

        this.logs = [...this.logs, `[${time}] ${prefix}${msg}`];
        setTimeout(() => {
          const pane = document.getElementById('coreOutputPane');
          if (pane) pane.scrollTop = pane.scrollHeight;
        }, 30);
      },

      clearLogs() {
        this.logs = [`[${new Date().toLocaleTimeString()}] [Console nettoyée]`];
      },

      async copyLogs() {
        try {
          await navigator.clipboard.writeText(this.terminalText);
          this.logMsg('Logs copiés dans le presse-papier.', 'success');
          if (window.melodi && window.melodi.toast && window.melodi.toast.success) {
            window.melodi.toast.success('Logs copiés dans le presse-papier.');
          }
        } catch (e) {
          this.logMsg('Impossible de copier automatiquement les logs.', 'error');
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
        this.logMsg(`Enregistrement et test du serveur Hub : ${trimmed}...`, 'process');

        try {
          const res = await window.melodi.api.post(
            '/api/admin/base/hub/config',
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
            this.logMsg(`Hub enregistré mais connexion impossible : ${res.connection_error}`, 'error');
          } else {
            this.hubConfigFeedback = {
              type: 'success',
              message: (res && res.message) || `Serveur Hub configuré : ${this.hubUrl}`,
            };
            this.logMsg(`Serveur Hub configuré et connecté : ${this.hubUrl}`, 'success');
            await this.checkHubCoreUpdate();
          }
        } catch (err) {
          const msg = (err && err.data && err.data.error) || (err && err.message) || 'Erreur lors de la sauvegarde.';
          this.hubConfigFeedback = { type: 'danger', message: msg };
          this.logMsg(`Erreur configuration Hub : ${msg}`, 'error');
        } finally {
          this.savingHubConfig = false;
        }
      },

      async checkHubCoreUpdate() {
        this.checkingHub = true;
        this.hubStatus = 'idle';
        const plat = this.selectedPlatform || 'all';
        this.logMsg(`Interrogation du Hub (${this.hubUrl}) pour les releases Core (${plat})...`, 'process');

        try {
          const data = await window.melodi.api.get('/api/base/hub/check-updates', {
            params: { target_platform: plat },
            cache: { strategy: 'network-only' },
            notifyOnError: false,
          });

          if (!data || data.status === 'error' || data.error) {
            this.hubStatus = 'error';
            this.hubStatusTitle = 'Erreur de connexion au Hub';
            this.hubStatusDesc = (data && data.error) || "Impossible d'accéder au serveur Hub.";
            this.releases = [];
            this.logMsg(`Erreur Hub : ${this.hubStatusDesc}`, 'error');
            return;
          }

          if (data.hub_url) {
            this.hubUrl = data.hub_url;
            if (!this.showHubConfig) this.hubUrlInput = data.hub_url;
          }

          let rels = Array.isArray(data.core_releases) ? data.core_releases : [];
          if (rels.length === 0 && data.core_update) {
            rels = [
              {
                version: data.core_update.version,
                target_platform: data.core_update.target_platform || 'all',
                download_url: data.core_update.download_url,
                signature_hash: data.core_update.signature_hash || '',
                description: data.core_update.release_notes || '',
              },
            ];
          }

          this.releases = rels;
          if (rels.length > 0) {
            this.selectedReleaseVersion = rels[0].version;
            const latestVer = rels[0].version;
            if (compareSemver(latestVer, this.currentVersion) > 0) {
              this.hubStatus = 'update_available';
              this.hubStatusTitle = `Mise à jour v${latestVer} disponible !`;
              this.hubStatusDesc = `Une nouvelle release compatible du Core MELODI est disponible sur le Hub.`;
              this.logMsg(`Nouvelle version Core détectée : v${latestVer} (actuelle : v${this.currentVersion}).`, 'success');
            } else {
              this.hubStatus = 'up_to_date';
              this.hubStatusTitle = `Le Core est à jour (v${this.currentVersion})`;
              this.hubStatusDesc = 'Vous utilisez la version la plus récente du noyau MELODI ERP pour cette plateforme.';
              this.logMsg(`Core à jour (v${this.currentVersion}).`, 'success');
            }
          } else {
            this.selectedReleaseVersion = '';
            this.hubStatus = 'up_to_date';
            this.hubStatusTitle = `Le Core est à jour (v${this.currentVersion})`;
            this.hubStatusDesc = "Aucune nouvelle release n'a été publiée pour cette plateforme.";
            this.logMsg(`Aucune nouvelle release publiée pour ${plat}.`, 'info');
          }
        } catch (err) {
          const msg = (err && err.message) || 'Erreur de communication avec le Hub.';
          this.hubStatus = 'error';
          this.hubStatusTitle = 'Impossible de contacter le Hub';
          this.hubStatusDesc = msg;
          this.releases = [];
          this.logMsg(`Échec de la connexion Hub : ${msg}`, 'error');
        } finally {
          this.checkingHub = false;
        }
      },

      formatReleaseOption(rel, idx) {
        let tag = '';
        if (rel.version === this.currentVersion) tag = ' (Actuelle)';
        else if (idx === 0) tag = ' (Dernière)';
        const platTag =
          rel.target_platform && rel.target_platform !== 'all'
            ? ` [${String(rel.target_platform).toUpperCase()}]`
            : '';
        return `v${rel.version}${platTag}${tag}`;
      },

      async applyRemoteCoreUpdate() {
        if (this.isDocker) {
          this.logMsg('La mise à jour du Core est verrouillée sous Docker. Utilisez MELODI Launcher.', 'error');
          return;
        }
        const rel = this.selectedRelease;
        if (!rel || !rel.download_url) {
          this.logMsg('URL de téléchargement introuvable pour cette version.', 'error');
          return;
        }
        if (!confirm(`Confirmer la mise à jour du Core vers la version v${rel.version} ?`)) return;

        this.applyingRemote = true;
        this.logMsg(`Téléchargement et installation du Core v${rel.version} depuis le Hub...`, 'process');

        try {
          const data = await window.melodi.api.post(
            '/api/admin/base/hub/update-remote-core',
            {
              download_url: rel.download_url,
              module_hash: rel.signature_hash || '',
              hash: rel.signature_hash || '',
              allow_backup: this.allowBackup,
              allow_upgrade: this.allowUpgrade,
            },
            { notifyOnError: false, timeout: 120000 }
          );

          if (data && (data.success || data.message)) {
            this.logMsg(data.message || `Mise à jour v${rel.version} appliquée avec succès !`, 'success');
            this.logMsg('Redémarrage du serveur en cours...', 'process');
            const pinger = new PingSever({
              message: "Mise à jour du Core effectuée. Redémarrage de l'application...",
            });
            pinger.ping(
              () => window.location.reload(),
              () => window.location.reload()
            );
          } else {
            this.logMsg(`Erreur lors de la mise à jour : ${(data && (data.error || data.message)) || 'Erreur inconnue'}`, 'error');
            this.applyingRemote = false;
          }
        } catch (err) {
          const msg = (err && err.data && err.data.error) || (err && err.message) || 'Erreur système';
          this.logMsg(`Erreur lors de la mise à jour : ${msg}`, 'error');
          this.applyingRemote = false;
        }
      },

      triggerFilePicker() {
        if (this.isDocker || this.uploadingZip) return;
        const input = document.getElementById('coreUpdateFileInput');
        if (input) input.click();
      },

      onFileChange(event) {
        const files = event && event.target && event.target.files;
        if (files && files.length > 0) {
          this.setSelectedFile(files[0]);
        }
      },

      onFileDrop(event) {
        event.preventDefault();
        this.dragOver = false;
        if (this.isDocker || this.uploadingZip) return;
        const files = event.dataTransfer && event.dataTransfer.files;
        if (files && files.length > 0) {
          this.setSelectedFile(files[0]);
        }
      },

      setSelectedFile(file) {
        if (!file) return;
        if (!file.name.toLowerCase().endsWith('.zip')) {
          this.logMsg(`Fichier rejeté (${file.name}) : seule une archive .zip est acceptée.`, 'error');
          return;
        }
        rawSelectedFile = file;
        this.selectedFile = { name: file.name, size: file.size };
        this.logMsg(`Archive sélectionnée : ${file.name} (${(file.size / 1024 / 1024).toFixed(2)} Mo).`, 'info');
      },

      clearSelectedFile() {
        rawSelectedFile = null;
        this.selectedFile = null;
        const input = document.getElementById('coreUpdateFileInput');
        if (input) input.value = '';
      },

      async submitManualZip() {
        if (this.isDocker) {
          this.logMsg('La mise à jour du Core est désactivée dans un conteneur Docker.', 'error');
          return;
        }
        if (!rawSelectedFile) {
          this.logMsg('Veuillez sélectionner une archive .zip avant de lancer la mise à jour.', 'error');
          return;
        }

        this.uploadingZip = true;
        this.logMsg(`Initialisation du téléversement du Core (${rawSelectedFile.name})...`, 'process');

        const formData = new FormData();
        formData.append('file', rawSelectedFile);
        if (this.allowBackup) formData.append('allow_backup', 'true');
        if (this.allowUpgrade) formData.append('allow_upgrade', 'true');

        const hash = (this.manualHash || '').trim();
        if (hash) {
          this.logMsg("Vérification de l'empreinte numérique SHA-256...", 'process');
          try {
            const calculated = await calculateSHA256(rawSelectedFile);
            if (calculated.toLowerCase() !== hash.toLowerCase()) {
              this.logMsg(`Hash SHA-256 invalide ! Calculé : ${calculated.substring(0, 16)}...`, 'error');
              this.uploadingZip = false;
              return;
            }
            this.logMsg('Signature SHA-256 vérifiée avec succès.', 'success');
            formData.append('module_hash', hash);
          } catch (err) {
            this.logMsg("Erreur lors du calcul d'empreinte SHA-256.", 'error');
            this.uploadingZip = false;
            return;
          }
        }

        this.logMsg("Envoi de l'archive vers le serveur...", 'process');
        try {
          const data = await window.melodi.api.upload('/api/admin/base/update-core', formData, {
            notifyOnError: false,
            timeout: 120000,
          });

          if (data && (data.success || data.message)) {
            this.logMsg(data.message || 'Mise à jour du Core réussie !', 'success');
            this.logMsg('Redémarrage du serveur en cours...', 'process');
            const pinger = new PingSever({
              message: "Mise à jour du Core effectuée. Redémarrage de l'application...",
            });
            pinger.ping(
              () => window.location.reload(),
              () => window.location.reload()
            );
          } else {
            this.logMsg((data && (data.error || data.message)) || 'Échec de la mise à jour du Core.', 'error');
            this.uploadingZip = false;
          }
        } catch (err) {
          const msg = (err && err.data && err.data.error) || (err && err.message) || 'Erreur de communication serveur.';
          this.logMsg(`Erreur lors du téléversement : ${msg}`, 'error');
          this.uploadingZip = false;
        }
      },
    },

    mounted() {
      this.checkHubCoreUpdate();
      window.addEventListener('hashchange', () => {
        if (window.location.hash === '#hub-config') {
          this.showHubConfig = true;
          this.hubUrlInput = this.hubUrl;
        }
      });
    },

    template: { el: '#tpl-core-update' },
  });

  app.mount(mountEl);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', startCoreUpdateApp);
} else {
  setTimeout(startCoreUpdateApp, 0);
}
