/**
 * MELODI ERP — Local Servers & Offline Nodes SPA Controller
 */
import { createApp } from '/static/base/melodiJS/index.js';

interface LocalServerItem {
  id: number;
  name?: string;
  server_code: string;
  status: 'active' | 'revoked' | string;
  last_seen_at?: string | null;
  last_sync_at?: string | null;
  ip_address?: string | null;
}

interface LocalServersApiResponse {
  servers?: LocalServerItem[];
}

document.addEventListener('DOMContentLoaded', () => {
  const mountEl = document.getElementById('local-servers-app');
  if (!mountEl) return;

  createApp({
    delimiters: ['[[', ']]'],
    data() {
      return {
        servers: [] as LocalServerItem[],
        loading: true,
        error: null as string | null,
      };
    },
    computed: {
      totalCount(): number {
        return this.servers.length;
      },
      activeCount(): number {
        return this.servers.filter((s: LocalServerItem) => s.status === 'active').length;
      },
      revokedCount(): number {
        return this.servers.filter((s: LocalServerItem) => s.status === 'revoked').length;
      },
      syncedRecentlyCount(): number {
        const oneDayAgo = Date.now() - 24 * 60 * 60 * 1000;
        return this.servers.filter(
          (s: LocalServerItem) => s.last_sync_at && new Date(s.last_sync_at).getTime() > oneDayAgo
        ).length;
      },
    },
    methods: {
      async loadServers(): Promise<void> {
        this.loading = true;
        this.error = null;
        try {
          const data = (window.melodi?.api
            ? await window.melodi.api.get('/api/admin/base/local-servers')
            : await (await fetch('/api/admin/base/local-servers')).json()) as LocalServersApiResponse;
          this.servers = data?.servers || [];
        } catch (err: unknown) {
          this.error = err instanceof Error ? err.message : 'Erreur de chargement';
        } finally {
          this.loading = false;
        }
      },
      formatDate(iso?: string | null): string {
        if (!iso) return '—';
        try {
          return new Date(iso).toLocaleString();
        } catch {
          return iso;
        }
      },
      async toggleStatus(server: LocalServerItem): Promise<void> {
        const action = server.status === 'active' ? 'revoke' : 'activate';
        try {
          if (window.melodi?.api) {
            await window.melodi.api.post(`/api/admin/base/local-servers/${server.id}/${action}`);
          } else {
            await fetch(`/api/admin/base/local-servers/${server.id}/${action}`, { method: 'POST' });
          }
          await this.loadServers();
        } catch (err: unknown) {
          this.error = err instanceof Error ? err.message : 'Erreur';
        }
      },
    },
    hooks: {
      mounted() {
        void this.loadServers();
      },
    },
  }).mount(mountEl);
});
