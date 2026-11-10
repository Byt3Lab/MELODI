// @ts-nocheck
export const SessionsListView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      regenerating: false,
    };
  },
  computed: {
    sessions() {
      return this.$store.state.sessions || [];
    },
  },
  methods: {
    goBack() {
      this.$router.push('/list');
    },
    async regenerateSecretKey() {
      if (!confirm('ATTENTION : Régénérer la clé secrète invalidera immédiatement toutes les sessions actives. Vous devrez vous reconnecter. Continuer ?')) {
        return;
      }
      this.regenerating = true;
      try {
        const res = await window.melodi.api.post('/api/base/sessions/regenerate-secret');
        if (res && res.success !== false) {
          alert('Clé secrète régénérée avec succès. Redirection...');
          window.location.href = '/admin/login';
        } else {
          alert((res && res.error) || 'Erreur lors de la régénération');
        }
      } catch (e) {
        alert(e.message || 'Erreur réseau');
      } finally {
        this.regenerating = false;
      }
    },
  },
  mounted() {
    this.$store.dispatch('fetchSessions');
  },
  template: { el: '#tpl-sessions-list' },
};
