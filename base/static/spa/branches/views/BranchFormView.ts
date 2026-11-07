// @ts-nocheck
import { MelodiGeoCascade } from '/static/base/components/melodi-geo-cascade.js';
import { MelodiBranchSelect } from '/static/base/components/melodi-branch-select.js';
import { MelodiContactSelect } from '/static/base/components/melodi-contact-select.js';
import { MelodiMediaPicker } from '/static/base/components/melodi-media-picker.js';

export const BranchFormView = {
  delimiters: ['[[', ']]'],
  components: {
    MelodiGeoCascade,
    MelodiBranchSelect,
    MelodiContactSelect,
    MelodiMediaPicker,
  },
  data() {
    return {
      activeTab: 'general',
      form: {
        branch_id: null,
        name: '',
        code: '',
        description: '',
        parent_branch_id: '',
        manager_contact_id: '',
        selected_types: [],
        is_active: true,
        // Géographie & Adresse
        country: '',
        state: '',
        city: '',
        city_id: '',
        zone_id: '',
        street: '',
        street2: '',
        zip_code: '',
        latitude: '',
        longitude: '',
        // Fiscalité & Contact
        tax_zone_id: '',
        currency_code: 'XAF',
        timezone: 'Africa/Douala',
        email: '',
        phone: '',
        // Médias
        media_ids: [],
        video_url: '',
      },
      taxZones: [],
      saving: false,
    };
  },

  computed: {
    isEdit() {
      return !!this.form.branch_id;
    },
    types() {
      return this.$store.state.types || [];
    },
  },

  methods: {
    goBack() {
      this.$router.push('/list');
    },

    setTab(tab) {
      this.activeTab = tab;
    },

    onGeoChange(geo) {
      if (geo.countryId) this.form.country = geo.countryId;
      if (geo.regionId) this.form.state = String(geo.regionId);
      if (geo.cityId) this.form.city_id = String(geo.cityId);
      if (geo.zoneId) this.form.zone_id = String(geo.zoneId);
    },

    async loadTaxZones() {
      try {
        const res = await window.melodi.api.get('/api/base/settings/taxes');
        if (res && res.data && res.data.success && res.data.data) {
          this.taxZones = res.data.data.zones || [];
        }
      } catch (e) {
        console.warn('Erreur chargement zones fiscales', e);
      }
    },

    async loadBranch(id) {
      const data = await this.$store.dispatch('fetchBranchDetail', id);
      if (data) {
        this.form = {
          branch_id: data.branch_id,
          name: data.name || '',
          code: data.code || '',
          description: data.description || '',
          parent_branch_id: data.parent_branch_id || '',
          manager_contact_id: data.manager_contact_id || '',
          selected_types: data.types_list || [],
          is_active: data.is_active !== false,
          country: data.country || '',
          state: data.state || '',
          city: data.city || '',
          city_id: data.city_id || '',
          zone_id: data.zone_id || '',
          street: data.street || '',
          street2: data.street2 || '',
          zip_code: data.zip_code || '',
          latitude: data.latitude || '',
          longitude: data.longitude || '',
          tax_zone_id: data.tax_zone_id || '',
          currency_code: data.currency_code || 'XAF',
          timezone: data.timezone || 'Africa/Douala',
          email: data.email || '',
          phone: data.phone || '',
          media_ids: data.media_ids || [],
          video_url: data.video_url || '',
        };
      }
    },

    async saveBranch() {
      this.saving = true;
      try {
        const ok = await this.$store.dispatch('saveBranch', this.form);
        if (ok) {
          this.$router.push('/list');
        }
      } finally {
        this.saving = false;
      }
    },
  },

  mounted() {
    this.$store.dispatch('fetchTypes');
    this.loadTaxZones();
    const params = this.$router.currentRoute ? this.$router.currentRoute.params : {};
    if (params && params.id) {
      this.loadBranch(params.id);
    }
  },

  template: { el: '#tpl-branch-form' },
};
