// @ts-nocheck
export const GeoSettingsView = {
  delimiters: ['[[', ']]'],
  template: { el: '#tpl-settings-geo' },
  data() {
    return {
      activeTab: 'countries',
      searchCountry: '',
      loading: false,

      // --- Pays ---
      showCountryModal: false,
      countryForm: {
        code_iso: '',
        name: '',
        phone_prefix: '',
        default_currency_code: 'XAF',
        is_active: true,
      },
      isEditingCountry: false,

      // --- Régions ---
      selectedCountryForRegions: '',
      showRegionModal: false,
      regionForm: {
        region_id: null,
        country_id: '',
        name: '',
        code: '',
        is_active: true,
      },
      isEditingRegion: false,

      // --- Villes ---
      selectedCountryForCities: '',
      selectedRegionForCities: '',
      showCityModal: false,
      cityForm: {
        city_id: null,
        region_id: '',
        name: '',
        code: '',
        postal_code: '',
        is_active: true,
      },
      isEditingCity: false,

      // --- Zones ---
      showZoneModal: false,
      zoneForm: {
        zone_id: null,
        name: '',
        description: '',
        country_ids: [],
        is_active: true,
      },
      isEditingZone: false,
    };
  },
  computed: {
    countries() {
      return this.$store.state.geoCountries || [];
    },
    regions() {
      return this.$store.state.geoRegions || [];
    },
    cities() {
      return this.$store.state.geoCities || [];
    },
    zones() {
      return this.$store.state.geoZones || [];
    },
    currencies() {
      return this.$store.state.currencies || [];
    },
    filteredCountries() {
      if (!this.searchCountry) return this.countries;
      const s = this.searchCountry.toLowerCase();
      return this.countries.filter(c =>
        (c.name && c.name.toLowerCase().includes(s)) ||
        (c.code_iso && c.code_iso.toLowerCase().includes(s))
      );
    },
  },
  watch: {
    selectedCountryForRegions(val) {
      if (val) {
        this.$store.dispatch('fetchGeoRegions', val);
      }
    },
    selectedCountryForCities(val) {
      if (val) {
        this.$store.dispatch('fetchGeoRegions', val).then(() => {
          if (this.regions.length > 0) {
            this.selectedRegionForCities = this.regions[0].id;
          } else {
            this.selectedRegionForCities = '';
          }
        });
      }
    },
    selectedRegionForCities(val) {
      if (val) {
        this.$store.dispatch('fetchGeoCities', val);
      }
    },
  },
  methods: {
    // ─── PAYS ───────────────────────────────────────────────────────────────
    openNewCountryModal() {
      this.isEditingCountry = false;
      this.countryForm = {
        code_iso: '',
        name: '',
        phone_prefix: '',
        default_currency_code: this.$store.state.defaultCurrency || 'XAF',
        is_active: true,
      };
      this.showCountryModal = true;
    },
    editCountry(c) {
      this.isEditingCountry = true;
      this.countryForm = {
        code_iso: c.code_iso,
        name: c.name,
        phone_prefix: c.phone_prefix || '',
        default_currency_code: c.default_currency_code || 'XAF',
        is_active: c.is_active !== false,
      };
      this.showCountryModal = true;
    },
    async saveCountry() {
      this.loading = true;
      try {
        const ok = await this.$store.dispatch('saveGeoCountry', this.countryForm);
        if (ok) this.showCountryModal = false;
      } finally {
        this.loading = false;
      }
    },
    async deleteCountry(c) {
      if (!confirm(`Supprimer le pays "${c.name}" (${c.code_iso}) ?`)) return;
      await this.$store.dispatch('deleteGeoCountry', c.code_iso);
    },

    // ─── RÉGIONS ────────────────────────────────────────────────────────────
    openNewRegionModal() {
      this.isEditingRegion = false;
      this.regionForm = {
        region_id: null,
        country_id: this.selectedCountryForRegions || (this.countries[0] ? this.countries[0].code_iso : ''),
        name: '',
        code: '',
        is_active: true,
      };
      this.showRegionModal = true;
    },
    editRegion(r) {
      this.isEditingRegion = true;
      this.regionForm = {
        region_id: r.id,
        country_id: r.country_id,
        name: r.name,
        code: r.code || r.id || '',
        is_active: r.is_active !== false,
      };
      this.showRegionModal = true;
    },
    async saveRegion() {
      this.loading = true;
      try {
        const ok = await this.$store.dispatch('saveGeoRegion', this.regionForm);
        if (ok) this.showRegionModal = false;
      } finally {
        this.loading = false;
      }
    },
    async deleteRegion(r) {
      if (!confirm(`Supprimer la région "${r.name}" ?`)) return;
      await this.$store.dispatch('deleteGeoRegion', { regionId: r.id, countryId: this.selectedCountryForRegions });
    },

    // ─── VILLES ─────────────────────────────────────────────────────────────
    openNewCityModal() {
      this.isEditingCity = false;
      this.cityForm = {
        city_id: null,
        region_id: this.selectedRegionForCities || (this.regions[0] ? this.regions[0].id : ''),
        name: '',
        code: '',
        postal_code: '',
        is_active: true,
      };
      this.showCityModal = true;
    },
    editCity(c) {
      this.isEditingCity = true;
      this.cityForm = {
        city_id: c.id,
        region_id: c.region_id,
        name: c.name,
        code: c.code || c.id || '',
        postal_code: c.postal_code || '',
        is_active: c.is_active !== false,
      };
      this.showCityModal = true;
    },
    async saveCity() {
      this.loading = true;
      try {
        const ok = await this.$store.dispatch('saveGeoCity', this.cityForm);
        if (ok) this.showCityModal = false;
      } finally {
        this.loading = false;
      }
    },
    async deleteCity(c) {
      if (!confirm(`Supprimer la ville "${c.name}" ?`)) return;
      await this.$store.dispatch('deleteGeoCity', { cityId: c.id, regionId: this.selectedRegionForCities });
    },

    // ─── ZONES ──────────────────────────────────────────────────────────────
    openNewZoneModal() {
      this.isEditingZone = false;
      this.zoneForm = {
        zone_id: null,
        name: '',
        description: '',
        country_ids: [],
        is_active: true,
      };
      this.showZoneModal = true;
    },
    editZone(z) {
      this.isEditingZone = true;
      const cIds = (z.countries || []).map(c => c.code_iso || c);
      this.zoneForm = {
        zone_id: z.id,
        name: z.name,
        description: z.description || '',
        country_ids: cIds,
        is_active: z.is_active !== false,
      };
      this.showZoneModal = true;
    },
    toggleZoneCountry(codeIso) {
      const idx = this.zoneForm.country_ids.indexOf(codeIso);
      if (idx > -1) {
        this.zoneForm.country_ids.splice(idx, 1);
      } else {
        this.zoneForm.country_ids.push(codeIso);
      }
    },
    async saveZone() {
      this.loading = true;
      try {
        const ok = await this.$store.dispatch('saveGeoZone', this.zoneForm);
        if (ok) this.showZoneModal = false;
      } finally {
        this.loading = false;
      }
    },
    async deleteZone(z) {
      if (!confirm(`Supprimer la zone géographique "${z.name}" ?`)) return;
      await this.$store.dispatch('deleteGeoZone', z.id);
    },
  },
  mounted() {
    this.$store.dispatch('fetchGeoCountries').then(countries => {
      if (countries && countries.length > 0) {
        if (!this.selectedCountryForRegions) {
          this.selectedCountryForRegions = countries[0].code_iso;
        }
        if (!this.selectedCountryForCities) {
          this.selectedCountryForCities = countries[0].code_iso;
        }
      }
    });
    this.$store.dispatch('fetchGeoZones');
    this.$store.dispatch('fetchCurrencies');
  },
};
