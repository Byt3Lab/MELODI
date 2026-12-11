interface ErrorStats {
    total_issues: number;
    total_occurrences: number;
    pending_count: number;
    synced_count: number;
    ignored_count: number;
    storage_bytes: number;
    modules: string[];
}

interface ErrorItem {
    id: string;
    error_id: string;
    fingerprint: string;
    source: string;
    severity: string;
    module_slug: string;
    module_version: string;
    core_version: string;
    error_code: string;
    exception_type: string;
    message: string;
    occurrences_count: number;
    unsynced_count: number;
    storage_bytes: number;
    first_seen_at: string | null;
    last_seen_at: string | null;
    sync_status: string;
    last_synced_at: string | null;
    stacktrace?: string;
    context?: Record<string, unknown>;
    tags?: Record<string, string>;
}

interface SyncStatus {
    enabled: boolean;
    auto_sync: boolean;
    last_sent_at: string;
    next_send_at: string;
    last_status: string;
    last_error: string;
    blocked_reason: string;
    can_send_now: boolean;
    send_disabled_reason: string;
    interval_min_days: number;
    interval_max_days: number;
    stats: ErrorStats;
}

const API_BASE = "/api/admin/base/errors";

function formatBytes(bytes: number): string {
    if (!bytes || bytes <= 0) return "0 o";
    if (bytes < 1024) return `${bytes} o`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} Ko`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} Mo`;
}

function formatDate(iso: string | null | undefined): string {
    if (!iso) return "—";
    try {
        const d = new Date(iso);
        if (Number.isNaN(d.getTime())) return iso;
        return d.toLocaleString("fr-FR", {
            dateStyle: "short",
            timeStyle: "short",
        });
    } catch {
        return iso;
    }
}

function escapeHtml(text: string): string {
    return String(text || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function statusBadgeHtml(status: string): string {
    const map: Record<string, { label: string; cls: string }> = {
        pending: { label: "En attente", cls: "ds-badge-warning" },
        synced: { label: "Envoyé", cls: "ds-badge-success" },
        failed: { label: "Échec", cls: "ds-badge-danger" },
        ignored: { label: "Ignoré", cls: "ds-badge-secondary" },
    };
    const info = map[status] || { label: status, cls: "ds-badge-secondary" };
    return `<span class="ds-badge ${info.cls}">${escapeHtml(info.label)}</span>`;
}

class ErrorTrackingAdminApp {
    private alertBox: HTMLElement | null;
    private tableBody: HTMLElement | null;
    private btnSendHub: HTMLButtonElement | null;
    private filterSearch: HTMLInputElement | null;
    private filterModule: HTMLSelectElement | null;
    private filterSeverity: HTMLSelectElement | null;
    private filterStatus: HTMLSelectElement | null;
    private toggleEnabled: HTMLInputElement | null;
    private toggleAutoSync: HTMLInputElement | null;
    private detailModal: HTMLElement | null;
    private searchTimer: number | null = null;

    constructor() {
        this.alertBox = document.getElementById("et-alert-box");
        this.tableBody = document.getElementById("et-table-body");
        this.btnSendHub = document.getElementById("et-btn-send-hub") as HTMLButtonElement | null;
        this.filterSearch = document.getElementById("et-filter-search") as HTMLInputElement | null;
        this.filterModule = document.getElementById("et-filter-module") as HTMLSelectElement | null;
        this.filterSeverity = document.getElementById("et-filter-severity") as HTMLSelectElement | null;
        this.filterStatus = document.getElementById("et-filter-status") as HTMLSelectElement | null;
        this.toggleEnabled = document.getElementById("et-toggle-enabled") as HTMLInputElement | null;
        this.toggleAutoSync = document.getElementById("et-toggle-autosync") as HTMLInputElement | null;
        this.detailModal = document.getElementById("et-detail-modal");
    }

    public init(): void {
        if (!document.getElementById("melodi-error-tracking-app")) return;
        this.bindEvents();
        void this.refreshAll();
    }

    private showAlert(message: string, type: "success" | "error" | "info" = "info"): void {
        if (!this.alertBox) return;
        this.alertBox.textContent = message;
        this.alertBox.className = `et-alert et-alert-${type} mb-3`;
    }

    private bindEvents(): void {
        document.getElementById("et-btn-refresh")?.addEventListener("click", () => {
            void this.refreshAll();
        });

        this.btnSendHub?.addEventListener("click", () => {
            void this.sendNow();
        });

        this.toggleEnabled?.addEventListener("change", () => {
            void this.saveSettings({ enabled: Boolean(this.toggleEnabled?.checked) });
        });

        this.toggleAutoSync?.addEventListener("change", () => {
            void this.saveSettings({ auto_sync: Boolean(this.toggleAutoSync?.checked) });
        });

        this.filterSearch?.addEventListener("input", () => {
            if (this.searchTimer !== null) window.clearTimeout(this.searchTimer);
            this.searchTimer = window.setTimeout(() => void this.loadEvents(), 250);
        });

        [this.filterModule, this.filterSeverity, this.filterStatus].forEach((el) => {
            el?.addEventListener("change", () => void this.loadEvents());
        });

        document.querySelectorAll<HTMLButtonElement>(".et-purge-btn").forEach((btn) => {
            btn.addEventListener("click", () => {
                const mode = btn.dataset.purgeMode || "synced";
                void this.purge(mode);
            });
        });

        document.getElementById("et-modal-close")?.addEventListener("click", () => this.closeModal());
        document.getElementById("et-modal-backdrop")?.addEventListener("click", () => this.closeModal());

        this.tableBody?.addEventListener("click", (ev) => {
            const target = (ev.target as HTMLElement | null)?.closest<HTMLButtonElement>("button[data-action]");
            if (!target) return;
            const action = target.dataset.action;
            const id = target.dataset.id || "";
            if (!id) return;
            if (action === "detail") void this.openDetail(id);
            else if (action === "ignore") void this.updateStatus(id, "ignored");
            else if (action === "reopen") void this.updateStatus(id, "pending");
            else if (action === "delete") void this.deleteEvent(id);
        });
    }

    private async refreshAll(): Promise<void> {
        await Promise.all([this.loadStatus(), this.loadEvents()]);
    }

    private async loadStatus(): Promise<void> {
        try {
            const res = await fetch(`${API_BASE}/status`, { credentials: "same-origin" });
            if (!res.ok) return;
            const data: SyncStatus = await res.json();
            this.renderStatus(data);
        } catch (err) {
            this.showAlert(`Erreur chargement statut : ${String(err)}`, "error");
        }
    }

    private renderStatus(status: SyncStatus): void {
        const stats = status.stats || {
            total_issues: 0,
            total_occurrences: 0,
            pending_count: 0,
            synced_count: 0,
            ignored_count: 0,
            storage_bytes: 0,
            modules: [],
        };

        const setText = (id: string, val: string) => {
            const el = document.getElementById(id);
            if (el) el.textContent = val;
        };

        setText("et-kpi-issues", String(stats.total_issues));
        setText("et-kpi-occurrences", String(stats.total_occurrences));
        setText("et-kpi-pending", String(stats.pending_count));
        setText("et-kpi-storage", formatBytes(stats.storage_bytes));
        setText("et-last-sent", formatDate(status.last_sent_at));
        setText("et-next-send", formatDate(status.next_send_at));

        if (this.toggleEnabled) this.toggleEnabled.checked = Boolean(status.enabled);
        if (this.toggleAutoSync) this.toggleAutoSync.checked = Boolean(status.auto_sync);

        const badge = document.getElementById("et-sync-badge");
        if (badge) {
            badge.textContent = status.blocked_reason
                ? "Envoi bloqué (dev/local)"
                : stats.pending_count === 0
                  ? "Rien à envoyer"
                  : `${stats.pending_count} en attente`;
        }

        if (this.btnSendHub) {
            this.btnSendHub.disabled = !status.can_send_now;
            this.btnSendHub.title = status.send_disabled_reason || "Envoyer les rapports en attente vers MELODI Hub";
        }
    }

    private async loadEvents(): Promise<void> {
        if (!this.tableBody) return;
        const params = new URLSearchParams();
        if (this.filterSearch?.value.trim()) params.set("q", this.filterSearch.value.trim());
        if (this.filterModule?.value && this.filterModule.value !== "all") params.set("module_slug", this.filterModule.value);
        if (this.filterSeverity?.value && this.filterSeverity.value !== "all") params.set("severity", this.filterSeverity.value);
        if (this.filterStatus?.value && this.filterStatus.value !== "all") params.set("sync_status", this.filterStatus.value);

        try {
            const res = await fetch(`${API_BASE}?${params.toString()}`, { credentials: "same-origin" });
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            const data: { items: ErrorItem[]; stats: ErrorStats } = await res.json();
            this.populateModules(data.stats?.modules || []);
            this.renderRows(data.items || []);
        } catch (err) {
            this.tableBody.innerHTML = `<tr><td colspan="6" class="text-center py-4 text-danger">${escapeHtml(String(err))}</td></tr>`;
        }
    }

    private populateModules(modules: string[]): void {
        if (!this.filterModule) return;
        const current = this.filterModule.value;
        const opts = ['<option value="all">Tous les modules</option>'];
        for (const m of modules) {
            opts.push(`<option value="${escapeHtml(m)}">${escapeHtml(m)}</option>`);
        }
        this.filterModule.innerHTML = opts.join("");
        if (modules.includes(current)) {
            this.filterModule.value = current;
        }
    }

    private renderRows(items: ErrorItem[]): void {
        if (!this.tableBody) return;
        if (!items.length) {
            this.tableBody.innerHTML = `<tr><td colspan="6" class="text-center py-4 et-muted-text">Aucun bug répertorié pour ces filtres.</td></tr>`;
            return;
        }

        this.tableBody.innerHTML = items
            .map((item) => {
                const toggleBtn =
                    item.sync_status === "ignored"
                        ? `<button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" data-action="reopen" data-id="${escapeHtml(item.id)}">Réactiver</button>`
                        : `<button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" data-action="ignore" data-id="${escapeHtml(item.id)}">Ignorer</button>`;

                return `
                <tr>
                    <td>
                        <div class="et-code-pill">${escapeHtml(item.error_id)}</div>
                        <div class="small fw-semibold mt-1">${escapeHtml(item.module_slug)} <span class="et-muted-text">v${escapeHtml(item.module_version)}</span></div>
                    </td>
                    <td>
                        <div class="fw-semibold small">${escapeHtml(item.exception_type)} · <span class="et-muted-text">${escapeHtml(item.error_code)}</span></div>
                        <div class="et-error-msg et-muted-text" title="${escapeHtml(item.message)}">${escapeHtml(item.message)}</div>
                    </td>
                    <td>
                        <strong>${item.occurrences_count}</strong>
                        <div class="small et-muted-text">${formatBytes(item.storage_bytes)}</div>
                    </td>
                    <td>${statusBadgeHtml(item.sync_status)}</td>
                    <td class="small et-muted-text">${formatDate(item.last_seen_at)}</td>
                    <td class="text-end">
                        <div class="d-flex flex-wrap justify-content-end gap-1">
                            <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" data-action="detail" data-id="${escapeHtml(item.id)}">Détails</button>
                            ${toggleBtn}
                            <button type="button" class="ds-btn ds-btn-danger ds-btn-sm" data-action="delete" data-id="${escapeHtml(item.id)}">Suppr.</button>
                        </div>
                    </td>
                </tr>`;
            })
            .join("");
    }

    private async openDetail(id: string): Promise<void> {
        try {
            const res = await fetch(`${API_BASE}/${encodeURIComponent(id)}`, { credentials: "same-origin" });
            if (!res.ok) return;
            const { item }: { item: ErrorItem } = await res.json();
            const setText = (elId: string, val: string) => {
                const el = document.getElementById(elId);
                if (el) el.textContent = val;
            };
            setText("et-detail-title", `${item.error_id} — ${item.exception_type} (${item.module_slug})`);
            setText(
                "et-detail-meta",
                `Fingerprint: ${item.fingerprint} | Code: ${item.error_code} | Occurrences: ${item.occurrences_count} | Taille: ${formatBytes(item.storage_bytes)}`
            );
            setText("et-detail-message", item.message || "—");
            setText("et-detail-stacktrace", item.stacktrace || "Aucune stacktrace disponible.");
            setText("et-detail-context", JSON.stringify(item.context || {}, null, 2));
            this.detailModal?.classList.remove("d-none");
        } catch (err) {
            this.showAlert(`Impossible de charger le détail : ${String(err)}`, "error");
        }
    }

    private closeModal(): void {
        this.detailModal?.classList.add("d-none");
    }

    private async updateStatus(id: string, syncStatus: string): Promise<void> {
        const res = await fetch(`${API_BASE}/${encodeURIComponent(id)}/status`, {
            method: "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ sync_status: syncStatus }),
        });
        if (res.ok) {
            this.showAlert("Statut mis à jour.", "success");
            await this.refreshAll();
        }
    }

    private async deleteEvent(id: string): Promise<void> {
        if (!window.confirm("Supprimer définitivement cet enregistrement d'erreur local ?")) return;
        const res = await fetch(`${API_BASE}/${encodeURIComponent(id)}`, {
            method: "DELETE",
            credentials: "same-origin",
        });
        if (res.ok) {
            const data = await res.json();
            this.showAlert(`Erreur supprimée (${formatBytes(data.freed_bytes || 0)} libérés).`, "success");
            await this.refreshAll();
        }
    }

    private async purge(mode: string): Promise<void> {
        const labels: Record<string, string> = {
            synced: "toutes les erreurs déjà envoyées au Hub",
            ignored: "toutes les erreurs ignorées",
            older_than: "toutes les erreurs de plus de 30 jours",
            all: "L'INTÉGRALITÉ du journal d'erreurs local",
        };
        if (!window.confirm(`Confirmer la suppression de ${labels[mode] || mode} ?`)) return;
        const res = await fetch(`${API_BASE}/purge`, {
            method: "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ mode, older_than_days: 30 }),
        });
        if (res.ok) {
            const data = await res.json();
            this.showAlert(
                `Purge terminée : ${data.deleted_count || 0} entrée(s) supprimée(s), ${formatBytes(data.freed_bytes || 0)} libérés.`,
                "success"
            );
            await this.refreshAll();
        }
    }

    private async saveSettings(payload: Record<string, boolean>): Promise<void> {
        const res = await fetch(`${API_BASE}/settings`, {
            method: "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        if (res.ok) {
            const data: SyncStatus = await res.json();
            this.renderStatus(data);
            this.showAlert("Préférences de suivi des bugs enregistrées.", "success");
        }
    }

    private async sendNow(): Promise<void> {
        if (this.btnSendHub) this.btnSendHub.disabled = true;
        try {
            const res = await fetch(`${API_BASE}/send-now`, {
                method: "POST",
                credentials: "same-origin",
            });
            const data = await res.json();
            if (data.status === "ok") {
                this.showAlert(
                    `${data.sent_count} rapport(s) envoyé(s) au Hub. Prochain envoi automatique planifié le ${formatDate(data.next_send_at)}.`,
                    "success"
                );
            } else if (data.status === "skipped") {
                this.showAlert(data.reason || "Aucun bug en attente à envoyer.", "info");
            } else {
                this.showAlert(data.error || data.reason || "Échec de l'envoi vers le Hub.", "error");
            }
            await this.refreshAll();
        } catch (err) {
            this.showAlert(`Erreur lors de l'envoi : ${String(err)}`, "error");
        }
    }
}

document.addEventListener("DOMContentLoaded", () => {
    const app = new ErrorTrackingAdminApp();
    app.init();
});
