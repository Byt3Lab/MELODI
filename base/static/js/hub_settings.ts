import { createApp } from '/static/base/melodiJS/index.js';

interface TelemetryStatus {
  enabled: boolean;
  instance_uuid: string;
  hub_url: string;
  last_sent_at: string;
  next_send_at: string;
  last_status: string;
  last_error: string;
  is_dev_mode: boolean;
  is_local_mode: boolean;
  blocked_reason: string;
  can_send_now: boolean;
  cooldown_reason: string;
  interval_min_days: number;
  interval_max_days: number;
}

function startHubSettingsApp(): void {
  const mountEl = document.getElementById('hub-settings-app');
  if (!mountEl) return;

  const initialHubUrl = mountEl.getAttribute('data-hub-url') || 'https://melodi.byt3lab.com';
  const initialApiKey = mountEl.getAttribute('data-api-key') || '';
  const initialHasJwt = mountEl.getAttribute('data-has-jwt') === 'true';

  const app = createApp({
    template: { el: '#tpl-hub-settings' },
    data() {
      return {
        hubUrl: initialHubUrl,
        apiKey: initialApiKey,
        hasJwt: initialHasJwt,
        savingUrl: false,
        urlFeedback: '',
        urlFeedbackOk: true,
        generatingJwt: false,
        tokenFeedback: '',
        tokenFeedbackOk: true,

        telemetryLoading: true,
        telemetrySaving: false,
        telemetrySending: false,
        telemetryShowPreview: false,
        telemetryFeedback: '',
        telemetryFeedbackOk: true,
        telemetryStatus: {
          enabled: true,
          instance_uuid: '',
          hub_url: initialHubUrl,
          last_sent_at: '',
          next_send_at: '',
          last_status: 'never',
          last_error: '',
          is_dev_mode: false,
          is_local_mode: false,
          blocked_reason: '',
          can_send_now: true,
          cooldown_reason: '',
          interval_min_days: 2,
          interval_max_days: 7,
        } as TelemetryStatus,
        telemetryPreview: null as Record<string, unknown> | null,
      };
    },
    computed: {
      formattedPreview(): string {
        if (!this.telemetryPreview) return '{}';
        try {
          return JSON.stringify(this.telemetryPreview, null, 2);
        } catch {
          return '{}';
        }
      },
    },
    methods: {
      formatDate(iso?: string): string {
        if (!iso) return '—';
        try {
          return new Date(iso).toLocaleString(undefined, {
            year: 'numeric',
            month: 'short',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit',
          });
        } catch {
          return iso;
        }
      },
      async saveHubUrl() {
        const trimmed = (this.hubUrl || '').trim();
        if (!trimmed) return;
        this.savingUrl = true;
        this.urlFeedback = '';
        try {
          const res = await window.melodi.api.post('/api/base/hub/config', { hub_url: trimmed });
          if (res?.hub_url) this.hubUrl = res.hub_url;
          if (!res?.connection_error) {
            this.urlFeedbackOk = true;
            this.urlFeedback = res?.message || 'Serveur Hub enregistré.';
          } else {
            this.urlFeedbackOk = false;
            this.urlFeedback = `${res?.message || 'Erreur'} (${res.connection_error})`;
          }
        } catch (err: unknown) {
          this.urlFeedbackOk = false;
          this.urlFeedback = (err as Error)?.message || "Erreur réseau lors de l'enregistrement.";
        } finally {
          this.savingUrl = false;
        }
      },
      async generateJwtToken() {
        const trimmed = (this.apiKey || '').trim();
        if (!trimmed) return;
        this.generatingJwt = true;
        this.tokenFeedback = '';
        try {
          const res = await window.melodi.api.post('/api/base/hub/generate-token', { api_key: trimmed });
          if (res?.status === 'success') {
            this.hasJwt = true;
            this.tokenFeedbackOk = true;
            this.tokenFeedback = res?.message || 'Jeton JWT généré avec succès.';
          } else {
            this.tokenFeedbackOk = false;
            this.tokenFeedback = res?.error || 'Échec de la génération du jeton JWT.';
          }
        } catch (err: unknown) {
          this.tokenFeedbackOk = false;
          this.tokenFeedback = (err as Error)?.message || 'Erreur réseau lors de la génération du jeton.';
        } finally {
          this.generatingJwt = false;
        }
      },
      async loadTelemetry() {
        this.telemetryLoading = true;
        try {
          const res = await window.melodi.api.get('/api/base/hub/telemetry', {
            cache: { strategy: 'network-only' },
          });
          if (res?.data?.status) {
            this.telemetryStatus = res.data.status;
          }
          if (res?.data?.preview) {
            this.telemetryPreview = res.data.preview;
          }
        } catch (err: unknown) {
          this.telemetryFeedbackOk = false;
          this.telemetryFeedback = (err as Error)?.message || 'Erreur lors du chargement de la télémétrie.';
        } finally {
          this.telemetryLoading = false;
        }
      },
      async toggleTelemetry(e: Event) {
        const target = e.target as HTMLInputElement | null;
        const nextVal = target ? target.checked : !this.telemetryStatus.enabled;
        this.telemetrySaving = true;
        this.telemetryFeedback = '';
        try {
          const res = await window.melodi.api.post('/api/base/hub/telemetry/toggle', { enabled: nextVal });
          if (res?.data) {
            this.telemetryStatus = res.data;
          } else {
            this.telemetryStatus.enabled = nextVal;
          }
          this.telemetryFeedbackOk = true;
          this.telemetryFeedback = res?.message || (nextVal ? 'Télémétrie activée.' : 'Télémétrie désactivée.');
        } catch (err: unknown) {
          this.telemetryFeedbackOk = false;
          this.telemetryFeedback = (err as Error)?.message || 'Erreur lors de la mise à jour.';
        } finally {
          this.telemetrySaving = false;
        }
      },
      async sendTelemetryNow() {
        if (!this.telemetryStatus.can_send_now) {
          this.telemetryFeedbackOk = false;
          this.telemetryFeedback = this.telemetryStatus.cooldown_reason || "Prochain envoi non encore atteint.";
          return;
        }
        this.telemetrySending = true;
        this.telemetryFeedback = '';
        try {
          const res = await window.melodi.api.post('/api/base/hub/telemetry/send-now', {});
          if (res?.data) {
            this.telemetryStatus = res.data;
          }
          this.telemetryFeedbackOk = true;
          this.telemetryFeedback = res?.message || 'Statistiques envoyées avec succès.';
          await this.loadTelemetry();
        } catch (err: unknown) {
          this.telemetryFeedbackOk = false;
          this.telemetryFeedback = (err as Error)?.message || "Échec de l'envoi vers MELODI Hub.";
          await this.loadTelemetry();
        } finally {
          this.telemetrySending = false;
        }
      },
      togglePreview() {
        this.telemetryShowPreview = !this.telemetryShowPreview;
      },
    },
    mounted() {
      this.loadTelemetry();
    },
  });

  app.mount(mountEl);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', startHubSettingsApp);
} else {
  setTimeout(startHubSettingsApp, 0);
}
