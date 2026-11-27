// @ts-nocheck
import { createApp } from '/static/base/melodiJS/index.js';
import PingSever from '/static/base/utils/ping_server.js';

function formatBytes(bytes: number): string {
  const b = Number(bytes || 0);
  if (b < 1024) return `${b} o`;
  if (b < 1024 ** 2) return `${(b / 1024).toFixed(1)} Ko`;
  if (b < 1024 ** 3) return `${(b / 1024 ** 2).toFixed(2)} Mo`;
  return `${(b / 1024 ** 3).toFixed(2)} Go`;
}

function formatDuration(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(Number(totalSeconds || 0)));
  const days = Math.floor(s / 86400);
  const hours = Math.floor((s % 86400) / 3600);
  const mins = Math.floor((s % 3600) / 60);
  const secs = s % 60;
  const parts: string[] = [];
  if (days > 0) parts.push(`${days}j`);
  if (hours > 0 || days > 0) parts.push(`${hours}h`);
  if (mins > 0 || hours > 0 || days > 0) parts.push(`${mins}m`);
  parts.push(`${secs}s`);
  return parts.join(' ');
}

function startSystemStatusApp() {
  const mountEl = document.getElementById('melodi-system-status-app');
  if (!mountEl) return;
  const tplEl = document.getElementById('tpl-system-status-spa');
  const templateHtml = tplEl ? tplEl.innerHTML : '<div>Template introuvable</div>';
  const restartConfirmMsg =
    mountEl.getAttribute('data-restart-confirm') ||
    'Voulez-vous vraiment redémarrer les instances MELODI ? Le service sera brièvement indisponible (1 à 2 secondes).';
  const restartOverlayMsg =
    mountEl.getAttribute('data-restart-overlay') ||
    'Redémarrage des instances MELODI en cours, veuillez patienter...';

  const app = createApp({
    delimiters: ['[[', ']]'],
    data() {
      return {
        status: null as any,
        loading: false,
        restarting: false,
        error: null as string | null,
        autoRefresh: true,
        lastUpdated: null as string | null,
        timer: null as any,
      };
    },
    methods: {
      fmtBytes(n: number) {
        return formatBytes(n);
      },
      fmtUptime(s: number) {
        return formatDuration(s);
      },
      levelClass(pct: number) {
        const p = Number(pct || 0);
        if (p >= 85) return 'level-crit';
        if (p >= 65) return 'level-warn';
        return 'level-ok';
      },
      erpStoragePercent(partBytes: number) {
        const total = Number(this.status?.storage?.erp_total_bytes || 0);
        if (total <= 0) return 0;
        return Math.min(100, Math.round((Number(partBytes || 0) / total) * 100));
      },
      async fetchStatus() {
        this.loading = true;
        this.error = null;
        try {
          const res = await window.melodi.api.get('/api/base/system/status');
          if (res?.success === false) {
            this.error = res.error || 'Impossible de récupérer les métriques serveur.';
          } else {
            this.status = res?.data || res;
            this.lastUpdated = new Date().toLocaleTimeString('fr-FR');
          }
        } catch (e: any) {
          this.error = e?.message || 'Erreur réseau lors du chargement des métriques.';
        } finally {
          this.loading = false;
        }
      },
      toggleAutoRefresh() {
        this.autoRefresh = !this.autoRefresh;
        this.setupTimer();
      },
      setupTimer() {
        if (this.timer) {
          clearInterval(this.timer);
          this.timer = null;
        }
        if (this.autoRefresh) {
          this.timer = setInterval(() => {
            this.fetchStatus();
          }, 10000);
        }
      },
      async restartInstances() {
        if (this.restarting) return;
        if (!window.confirm(restartConfirmMsg)) return;

        this.restarting = true;
        this.error = null;
        if (this.timer) {
          clearInterval(this.timer);
          this.timer = null;
        }

        let bootInfo = { boot_id: null as string | null, boot_ts: null as number | null };
        try {
          const pingRes = await fetch('/api/base/ping', { cache: 'no-store' });
          if (pingRes.ok) {
            const pingData = await pingRes.json();
            bootInfo = {
              boot_id: pingData?.boot_id || null,
              boot_ts: typeof pingData?.boot_ts === 'number' ? pingData.boot_ts : null,
            };
          }
        } catch (_e) {
          // Ignore ping pre-check error
        }

        try {
          const res = await window.melodi.api.get('/api/base/restart_server');
          if (res?.status === 'error') {
            this.error = res.message || 'Impossible de redémarrer le serveur.';
            this.restarting = false;
            this.setupTimer();
            return;
          }
        } catch (e: any) {
          const errMsg = e?.data?.error || e?.data?.message || e?.message;
          if (e?.status && e.status >= 400) {
            this.error = errMsg || 'Le redémarrage du serveur est désactivé ou non autorisé.';
            this.restarting = false;
            this.setupTimer();
            return;
          }
          // Network drop expected if server exits quickly
        }

        const Pinger = window.PingSever || PingSever;
        const pinger = new Pinger({
          desable_page: true,
          await_connexion: true,
          max_ping: 45,
          interval: 1000,
          initial_boot_id: bootInfo.boot_id,
          initial_boot_ts: bootInfo.boot_ts,
          message: restartOverlayMsg,
        });
        pinger.ping(
          () => {
            window.location.reload();
          },
          () => {
            window.location.reload();
          }
        );
      },
    },
    async mounted() {
      await this.fetchStatus();
      this.setupTimer();
    },
    unmounted() {
      if (this.timer) clearInterval(this.timer);
    },
    template: templateHtml,
  });

  app.mount('#melodi-system-status-app');
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', startSystemStatusApp);
} else {
  startSystemStatusApp();
}
