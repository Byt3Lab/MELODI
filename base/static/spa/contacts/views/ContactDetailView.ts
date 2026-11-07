// @ts-nocheck
export const ContactDetailView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      contactId: null,
      showDeleteModal: false,
      deleting: false,
    };
  },

  computed: {
    contact() {
      return this.$store.state.currentContact;
    },
    loading() {
      return this.$store.state.loading;
    },
    error() {
      return this.$store.state.error;
    },
  },

  methods: {
    goBack() {
      this.$router.push('/list');
    },

    goToEdit() {
      if (this.contactId) {
        this.$router.push(`/edit/${encodeURIComponent(this.contactId)}`);
      }
    },

    confirmDelete() {
      this.showDeleteModal = true;
    },

    cancelDelete() {
      this.showDeleteModal = false;
    },

    async executeDelete() {
      if (!this.contactId) return;
      this.deleting = true;
      try {
        const success = await this.$store.dispatch('deleteContact', this.contactId);
        if (success) {
          this.cancelDelete();
          this.$router.push('/list');
        }
      } finally {
        this.deleting = false;
      }
    },
  },

  hooks: {
    async mounted() {
      let contactId = null;
      if (this.$router) {
        const p = typeof this.$router.params === 'function' ? this.$router.params() : (this.$router.params || {});
        contactId = p.id;
      }
      if (!contactId) {
        const hash = window.location.hash || '';
        const match = hash.match(/\/view\/([^\/?#]+)/);
        if (match) {
          contactId = decodeURIComponent(match[1]);
        } else {
          const urlParams = new URLSearchParams(window.location.search);
          contactId = urlParams.get('contact_id') || urlParams.get('id');
        }
      }
      this.contactId = contactId;
      if (this.contactId) {
        await this.$store.dispatch('fetchContactDetail', this.contactId);
      }
    },
  },

  template: { el: '#tpl-contact-detail' },
};
