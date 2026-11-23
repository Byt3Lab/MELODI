// @ts-nocheck
import { createApp } from '/static/base/melodiJS/index.js';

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

  const app = createApp({
    delimiters: ['[[', ']]'],
    data() {
      return {
        status: null as any,
        loading: false,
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
