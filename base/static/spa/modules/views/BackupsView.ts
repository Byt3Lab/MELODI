// @ts-nocheck
export const BackupsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-modules-backups' },
  data() {
    return {
      backups: [],
      loading: false,
      creating: false,
      restoringId: null,
      filterType: 'all',
      searchQuery: '',
      error: null,
      successMessage: null,
      requiresRestart: false,
      form: {
        target_type: 'module',
        target_name: '',
        note: '',
        include_db: false,
      },
    };
  },
  computed: {
    modules() {
      return this.$store.state.modules || [];
    },
    filteredBackups() {
      const q = (this.searchQuery || '').trim().toLowerCase();
      return (this.backups || []).filter((b: any) => {
        if (this.filterType !== 'all' && b.target_type !== this.filterType) {
          return false;
        }
        if (!q) return true;
        return (
          String(b.target_name || '').toLowerCase().includes(q) ||
          String(b.version || '').toLowerCase().includes(q) ||
          String(b.note || '').toLowerCase().includes(q) ||
          String(b.backup_id || '').toLowerCase().includes(q)
        );
      });
    },
  },
  methods: {
    goBack() {
      this.$router.push('/list');
    },
    formatSize(bytes: number) {
      const b = Number(bytes || 0);
      if (b < 1024) return `${b} o`;
      if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} Ko`;
      if (b < 1024 * 1024 * 1024) return `${(b / (1024 * 1024)).toFixed(2)} Mo`;
      return `${(b / (1024 * 1024 * 1024)).toFixed(2)} Go`;
    },
    formatDate(iso: string) {
      if (!iso) return '-';
      try {
        return new Date(iso).toLocaleString('fr-FR');
      } catch {
        return iso;
      }
    },
    typeLabel(t: string) {
      if (t === 'module') return 'Module';
      if (t === 'core') return 'Core MELODI';
      if (t === 'database') return 'Base de données';
      return t;
    },
    typeBadge(t: string) {
      if (t === 'module') return 'ds-badge ds-badge-primary';
      if (t === 'core') return 'ds-badge ds-badge-warning';
      if (t === 'database') return 'ds-badge ds-badge-success';
      return 'ds-badge ds-badge-secondary';
    },
    async loadBackups() {
      this.loading = true;
      this.error = null;
      try {
        const res = await window.melodi.api.get('/api/base/backups');
        this.backups = Array.isArray(res?.data) ? res.data : (Array.isArray(res) ? res : []);
      } catch (e: any) {
        this.error = e?.message || 'Impossible de charger les sauvegardes.';
      } finally {
        this.loading = false;
      }
    },
    async createBackup() {
      if (this.form.target_type === 'module' && !this.form.target_name) {
        this.error = 'Veuillez sélectionner un module à sauvegarder.';
        return;
      }
      this.creating = true;
      this.error = null;
      this.successMessage = null;
      try {
        const res = await window.melodi.api.post('/api/base/backups/create', {
          target_type: this.form.target_type,
          target_name: this.form.target_name,
          note: this.form.note,
          include_db: this.form.include_db,
        });
        if (res?.success === false) {
          this.error = res.error || 'Échec de la sauvegarde.';
        } else {
          this.successMessage = res?.message || 'Sauvegarde créée avec succès.';
          this.form.note = '';
          await this.loadBackups();
        }
      } catch (e: any) {
        this.error = e?.message || 'Erreur lors de la création de la sauvegarde.';
      } finally {
        this.creating = false;
      }
    },
    async restoreBackup(b: any) {
      const msg =
        `Restaurer ${this.typeLabel(b.target_type)} "${b.target_name}" vers la version ${b.version} ?\n\n` +
        `Une sauvegarde automatique de sécurité de la version actuelle sera créée avant la restauration (vous permettant aussi de revenir à la version actuelle).`;
      if (!confirm(msg)) return;

      this.restoringId = b.backup_id;
      this.error = null;
      this.successMessage = null;
      try {
        const res = await window.melodi.api.post(`/api/base/backups/${encodeURIComponent(b.backup_id)}/restore`, {
          create_safety_backup: true,
        });
        if (res?.success === false) {
          this.error = res.error || 'Échec de la restauration.';
        } else {
          this.successMessage = res?.message || 'Restauration effectuée avec succès.';
          this.requiresRestart = Boolean(res?.data?.requires_restart);
          await this.loadBackups();
        }
      } catch (e: any) {
        this.error = e?.message || 'Erreur lors de la restauration.';
      } finally {
        this.restoringId = null;
      }
    },
    async togglePin(b: any) {
      try {
        await window.melodi.api.post(`/api/base/backups/${encodeURIComponent(b.backup_id)}/pin`, {});
        await this.loadBackups();
      } catch (e: any) {
        this.error = e?.message || 'Erreur lors de l\'épinglage.';
      }
    },
    async deleteBackup(b: any) {
      if (b.pinned) {
        this.error = 'Désépinglez cette sauvegarde avant de la supprimer.';
        return;
      }
      if (!confirm(`Supprimer définitivement la sauvegarde ${b.backup_id} ?`)) return;
      try {
        const res = await window.melodi.api.delete(`/api/base/backups/${encodeURIComponent(b.backup_id)}`);
        if (res?.success === false) {
          this.error = res.error || 'Impossible de supprimer.';
        } else {
          this.successMessage = 'Sauvegarde supprimée.';
          await this.loadBackups();
        }
      } catch (e: any) {
        this.error = e?.message || 'Erreur lors de la suppression.';
      }
    },
    downloadUrl(b: any) {
      return `/api/base/backups/${encodeURIComponent(b.backup_id)}/download`;
    },
  },
  async mounted() {
    if (!this.modules.length) {
      await this.$store.dispatch('fetchModules');
    }
    if (!this.form.target_name && this.modules.length) {
      this.form.target_name = this.modules[0].name;
    }
    await this.loadBackups();
  },
};
