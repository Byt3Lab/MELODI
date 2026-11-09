// @ts-nocheck
export const EmailSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-email' },
  data() {
    return {
      saving: false,
      testing: false,
      testEmailAddress: '',
      showAccountModal: false,
      showTestModal: false,
      form: {
        email_backend: 'smtp',
        email_from_name: 'MELODI ERP',
        email_from_address: 'no-reply@melodi.local',
        ses_region: 'us-east-1',
        ses_access_key: '',
        ses_secret_key: '',
        postfix_sendmail_path: '/usr/sbin/sendmail',
      },
      accountForm: {
        smtp_id: '',
        name: '',
        host: '',
        port: 587,
        username: '',
        password: '',
        encryption: 'tls',
        from_email: '',
        is_active: true,
        max_per_month: 1000,
      },
    };
  },
  computed: {
    smtpAccounts() {
      return this.$store.state.smtpAccounts || [];
    },
    settings() {
      return this.$store.state.settings || {};
    },
  },
  watch: {
    settings: {
      immediate: true,
      handler(val) {
        if (val) {
          this.form.email_backend = val.email_backend || 'smtp';
          this.form.email_from_name = val.email_from_name || 'MELODI ERP';
          this.form.email_from_address = val.email_from_address || val.org_email || 'no-reply@melodi.local';
          this.form.ses_region = val.ses_region || 'us-east-1';
          this.form.ses_access_key = val.ses_access_key || '';
          this.form.ses_secret_key = val.ses_secret_key || '';
          this.form.postfix_sendmail_path = val.postfix_sendmail_path || '/usr/sbin/sendmail';
        }
      },
    },
  },
  methods: {
    openNewAccountModal() {
      this.accountForm = {
        smtp_id: '',
        name: '',
        host: '',
        port: 587,
        username: '',
        password: '',
        encryption: 'tls',
        from_email: this.form.email_from_address || '',
        is_active: true,
        max_per_month: 1000,
      };
      this.showAccountModal = true;
    },
    editAccount(acc) {
      this.accountForm = {
        smtp_id: acc.smtp_id,
        name: acc.name,
        host: acc.host,
        port: acc.port,
        username: acc.username,
        password: '',
        encryption: acc.encryption || 'tls',
        from_email: acc.from_email,
        is_active: acc.is_active,
        max_per_month: acc.max_per_month || 1000,
      };
      this.showAccountModal = true;
    },
    async saveAccount() {
      const ok = await this.$store.dispatch('saveSmtpAccount', this.accountForm);
      if (ok) {
        this.showAccountModal = false;
      }
    },
    async deleteAccount(acc) {
      if (!confirm(`Supprimer définitivement le compte SMTP "${acc.name}" ?`)) return;
      await this.$store.dispatch('deleteSmtpAccount', acc.smtp_id);
    },
    async saveGlobalEmail() {
      this.saving = true;
      try {
        await this.$store.dispatch('saveSettings', this.form);
      } finally {
        this.saving = false;
      }
    },
    async sendTest() {
      if (!this.testEmailAddress) return;
      this.testing = true;
      try {
        const ok = await this.$store.dispatch('sendTestEmail', this.testEmailAddress);
        if (ok) {
          this.showTestModal = false;
        }
      } finally {
        this.testing = false;
      }
    },
    refresh() {
      this.$store.dispatch('fetchSmtpAccounts');
      this.$store.dispatch('fetchSettings');
    },
  },
  mounted() {
    this.refresh();
  },
};
