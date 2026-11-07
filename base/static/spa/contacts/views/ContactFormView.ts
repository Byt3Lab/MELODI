// @ts-nocheck
export const ContactFormView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      isEdit: false,
      activeTab: 'general', // 'general', 'addresses', 'communication'
      activeAddrAccordion: 0,
      activeChanAccordion: 0,
      formData: {
        contact_id: null,
        type: 'person',
        name: '',
        first_name: '',
        last_name: '',
        company_name: '',
        job_title: '',
        email: '',
        phone: '',
        mobile: '',
        website: '',
        company_ids: [],
        roles: [],
        notes: '',
        addresses: [
          { type: '', country: '', state: '', city: '', zip_code: '', street: '', street2: '', is_default: true },
          { type: '', country: '', state: '', city: '', zip_code: '', street: '', street2: '', is_default: false },
          { type: '', country: '', state: '', city: '', zip_code: '', street: '', street2: '', is_default: false },
        ],
        channels: [
          { type: '', value: '', is_primary: true },
          { type: '', value: '', is_primary: false },
          { type: '', value: '', is_primary: false },
        ],
      },
      saving: false,
      formError: null,
    };
  },

  computed: {
    categories() {
      return this.$store.state.categories || [];
    },
    companies() {
      return this.$store.state.companies || [];
    },
    countries() {
      return this.$store.state.countries || [];
    },
    addressTypes() {
      return this.$store.state.addressTypes && this.$store.state.addressTypes.length > 0
        ? this.$store.state.addressTypes
        : [
            { value: 'office', label: 'Bureau (Office)' },
            { value: 'invoice', label: 'Facturation (Invoice)' },
            { value: 'delivery', label: 'Livraison (Delivery)' },
            { value: 'other', label: 'Autre' },
          ];
    },
    channelTypes() {
      return this.$store.state.channelTypes && this.$store.state.channelTypes.length > 0
        ? this.$store.state.channelTypes
        : [
            { value: 'email', label: 'Email secondaire' },
            { value: 'phone', label: 'Téléphone secondaire' },
            { value: 'whatsapp', label: 'WhatsApp' },
            { value: 'skype', label: 'Skype' },
            { value: 'linkedin', label: 'LinkedIn' },
            { value: 'other', label: 'Autre' },
          ];
    },
    loading() {
      return this.$store.state.loading;
    },
    pageTitle() {
      return this.isEdit ? 'Modifier le Contact' : 'Créer un nouveau contact';
    },
  },

  methods: {
    setActiveTab(tabName) {
      this.activeTab = tabName;
    },

    toggleAddrAccordion(index) {
      this.activeAddrAccordion = this.activeAddrAccordion === index ? -1 : index;
    },

    toggleChanAccordion(index) {
      this.activeChanAccordion = this.activeChanAccordion === index ? -1 : index;
    },

    toggleRole(slug) {
      const idx = this.formData.roles.indexOf(slug);
      if (idx > -1) {
        this.formData.roles.splice(idx, 1);
      } else {
        this.formData.roles.push(slug);
      }
    },

    toggleCompany(compId) {
      const idx = this.formData.company_ids.indexOf(compId);
      if (idx > -1) {
        this.formData.company_ids.splice(idx, 1);
      } else {
        this.formData.company_ids.push(compId);
      }
    },

    setDefaultAddress(index) {
      this.formData.addresses.forEach((addr, i) => {
        addr.is_default = (i === index);
      });
    },

    setPrimaryChannel(index) {
      this.formData.channels.forEach((chan, i) => {
        chan.is_primary = (i === index);
      });
    },

    goBack() {
      if (this.isEdit && this.formData.contact_id) {
        this.$router.push(`/view/${encodeURIComponent(this.formData.contact_id)}`);
      } else {
        this.$router.push('/list');
      }
    },

    async submitForm() {
      this.formError = null;

      // Validation du nom
      if (this.formData.type === 'person') {
        if (!this.formData.name) {
          const parts = [this.formData.first_name, this.formData.last_name].filter(Boolean);
          this.formData.name = parts.join(' ').trim();
        }
        if (!this.formData.name) {
          this.formError = 'Le nom complet du contact est obligatoire.';
          this.activeTab = 'general';
          return;
        }
      } else {
        if (!this.formData.name && this.formData.company_name) {
          this.formData.name = this.formData.company_name;
        }
        if (!this.formData.name) {
          this.formError = "La raison sociale de l'entreprise est obligatoire.";
          this.activeTab = 'general';
          return;
        }
      }

      this.saving = true;
      try {
        // Filtrer les adresses et canaux vides
        const cleanAddresses = (this.formData.addresses || []).filter(
          a => a && (a.type || a.street || a.city || a.country)
        );
        const cleanChannels = (this.formData.channels || []).filter(
          ch => ch && ch.type && ch.value
        );

        const payload = Object.assign({}, this.formData, {
          addresses: cleanAddresses,
          channels: cleanChannels,
        });

        const result = await this.$store.dispatch('saveContact', payload);
        if (result) {
          const newId = result.contact_id || this.formData.contact_id;
          if (newId) {
            this.$router.push(`/view/${encodeURIComponent(newId)}`);
          } else {
            this.$router.push('/list');
          }
        } else {
          this.formError = this.$store.state.error || "Échec de l'enregistrement du contact.";
        }
      } catch (err) {
        this.formError = err.message || 'Une erreur est survenue lors de la sauvegarde.';
      } finally {
        this.saving = false;
      }
    },
  },

  hooks: {
    async mounted() {
      await this.$store.dispatch('fetchFormOptions');

      let contactId = null;
      if (this.$router) {
        const p = typeof this.$router.params === 'function' ? this.$router.params() : (this.$router.params || {});
        contactId = p.id;
      }
      if (!contactId) {
        const hash = window.location.hash || '';
        const match = hash.match(/\/edit\/([^\/?#]+)/);
        if (match) {
          contactId = decodeURIComponent(match[1]);
        } else {
          const urlParams = new URLSearchParams(window.location.search);
          contactId = urlParams.get('contact_id') || urlParams.get('id');
        }
      }

      if (contactId) {
        this.isEdit = true;
        const c = await this.$store.dispatch('fetchContactDetail', contactId);
        if (c) {
          // Préparation des adresses (au moins 3 créneaux)
          const addrs = [];
          const srcAddrs = c.addresses || [];
          for (let i = 0; i < 3; i++) {
            if (srcAddrs[i]) {
              addrs.push({
                address_id: srcAddrs[i].address_id || null,
                type: srcAddrs[i].type || '',
                country: srcAddrs[i].country || '',
                state: srcAddrs[i].state || '',
                city: srcAddrs[i].city || '',
                zip_code: srcAddrs[i].zip_code || '',
                street: srcAddrs[i].street || '',
                street2: srcAddrs[i].street2 || '',
                is_default: Boolean(srcAddrs[i].is_default),
              });
            } else {
              addrs.push({
                address_id: null,
                type: '',
                country: '',
                state: '',
                city: '',
                zip_code: '',
                street: '',
                street2: '',
                is_default: i === 0 && srcAddrs.length === 0,
              });
            }
          }

          // Préparation des canaux (au moins 3 créneaux)
          const chans = [];
          const srcChans = c.channels || [];
          for (let i = 0; i < 3; i++) {
            if (srcChans[i]) {
              chans.push({
                channel_id: srcChans[i].channel_id || null,
                type: srcChans[i].type || '',
                value: srcChans[i].value || '',
                is_primary: Boolean(srcChans[i].is_primary),
              });
            } else {
              chans.push({
                channel_id: null,
                type: '',
                value: '',
                is_primary: i === 0 && srcChans.length === 0,
              });
            }
          }

          const compIds = c.company_ids || (c.companies ? c.companies.map(comp => comp.contact_id) : []);

          this.formData = {
            contact_id: c.contact_id,
            type: c.type || (c.is_person ? 'person' : 'company'),
            name: c.name || '',
            first_name: c.first_name || '',
            last_name: c.last_name || '',
            company_name: c.company_name || '',
            job_title: c.job_title || '',
            email: c.email || '',
            phone: c.phone || '',
            mobile: c.mobile || '',
            website: c.website || '',
            company_ids: compIds,
            roles: Array.isArray(c.roles) ? [...c.roles] : [],
            notes: c.notes || '',
            addresses: addrs,
            channels: chans,
          };
        }
      }
    },
  },

  template: { el: '#tpl-contact-form' },
};
