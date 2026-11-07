// @ts-nocheck
export const BranchGeoView = {
  delimiters: ['[[', ']]'],
  data() {
    return {
      activeTab: 'countries',
      loading: false,
      countries: [],
      regions: [],
      cities: [],
      zones: [],
      countryFilter: '',
      selectedCountryId: '',
      selectedRegionId: '',
      // Modals
      showCountryModal: false,
      countryForm: { code_iso: '', name: '', default_currency_code: 'XAF', phone_prefix: '', is_active: true },
      showRegionModal: false,
      regionForm: { region_id: null, country_id: '', name: '', code: '', is_active: true },
      showCityModal: false,
      cityForm: { city_id: null, region_id: '', name: '', postal_code: '', is_active: true },
      showZoneModal: false,
      zoneForm: { zone_id: null, name: '', description: '', is_active: true, country_ids: [] },
    };
  },

  methods: {
    goBack() {
      this.$router.push('/list');
    },

    setTab(tab) {
      this.activeTab = tab;
      if (tab === 'countries') this.loadCountries();
      if (tab === 'regions') this.loadRegions();
      if (tab === 'cities') this.loadCities();
      if (tab === 'zones') this.loadZones();
    },

    async loadCountries() {
      this.loading = true;
      try {
        let url = '/api/base/geo/countries';
        if (this.countryFilter) url += `?search=${encodeURIComponent(this.countryFilter)}`;
        const res = await window.melodi.api.get(url);
        if (res && res.data) {
          this.countries = res.data.data || [];
        }
      } catch (e) {
        console.warn('Erreur chargement pays', e);
      } finally {
        this.loading = false;
      }
    },

    async loadRegions() {
      this.loading = true;
      try {
        const country = this.selectedCountryId || (this.countries[0] && this.countries[0].code_iso) || 'CMR';
        this.selectedCountryId = country;
        const res = await window.melodi.api.get(`/api/base/geo/countries/${country}/regions`);
        if (res && res.data) {
          this.regions = res.data.data || [];
        }
      } catch (e) {
        console.warn('Erreur chargement régions', e);
      } finally {
        this.loading = false;
      }
    },

    async loadCities() {
      this.loading = true;
      try {
        const region = this.selectedRegionId || (this.regions[0] && this.regions[0].id);
        if (!region) {
          this.cities = [];
          this.loading = false;
          return;
        }
        this.selectedRegionId = region;
        const res = await window.melodi.api.get(`/api/base/geo/regions/${region}/cities`);
        if (res && res.data) {
          this.cities = res.data.data || [];
        }
      } catch (e) {
        console.warn('Erreur chargement villes', e);
      } finally {
        this.loading = false;
      }
    },

    async loadZones() {
      this.loading = true;
      try {
        const res = await window.melodi.api.get('/api/base/geo/zones');
        if (res && res.data) {
          this.zones = res.data.data || [];
        }
      } catch (e) {
        console.warn('Erreur chargement zones', e);
      } finally {
        this.loading = false;
      }
    },

    async saveCountry() {
      try {
        const res = await window.melodi.api.post('/api/base/geo/countries', this.countryForm);
        if (res && res.data && res.data.success) {
          this.showCountryModal = false;
          this.loadCountries();
        } else {
          alert((res && res.data && res.data.error) || 'Erreur enregistrement pays');
        }
      } catch (e) {
        alert(e.message || 'Erreur réseau');
      }
    },

    async deleteCountry(code) {
      if (!confirm(`Supprimer le pays ${code} ?`)) return;
      try {
        const res = await window.melodi.api.delete(`/api/base/geo/countries?country_id=${code}`);
        if (res && res.data && res.data.success) {
          this.loadCountries();
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      }
    },

    async saveRegion() {
      try {
        const res = await window.melodi.api.post('/api/base/geo/regions', this.regionForm);
        if (res && res.data && res.data.success) {
          this.showRegionModal = false;
          this.loadRegions();
        } else {
          alert((res && res.data && res.data.error) || 'Erreur enregistrement région');
        }
      } catch (e) {
        alert(e.message || 'Erreur réseau');
      }
    },

    async deleteRegion(id) {
      if (!confirm('Supprimer cette région ?')) return;
      try {
        const res = await window.melodi.api.delete(`/api/base/geo/regions?region_id=${id}`);
        if (res && res.data && res.data.success) {
          this.loadRegions();
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      }
    },

    async saveCity() {
      try {
        const res = await window.melodi.api.post('/api/base/geo/cities', this.cityForm);
        if (res && res.data && res.data.success) {
          this.showCityModal = false;
          this.loadCities();
        } else {
          alert((res && res.data && res.data.error) || 'Erreur enregistrement ville');
        }
      } catch (e) {
        alert(e.message || 'Erreur réseau');
      }
    },

    async deleteCity(id) {
      if (!confirm('Supprimer cette ville ?')) return;
      try {
        const res = await window.melodi.api.delete(`/api/base/geo/cities?city_id=${id}`);
        if (res && res.data && res.data.success) {
          this.loadCities();
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      }
    },

    async saveZone() {
      try {
        const res = await window.melodi.api.post('/api/base/geo/zones', this.zoneForm);
        if (res && res.data && res.data.success) {
          this.showZoneModal = false;
          this.loadZones();
        } else {
          alert((res && res.data && res.data.error) || 'Erreur enregistrement zone');
        }
      } catch (e) {
        alert(e.message || 'Erreur réseau');
      }
    },

    async deleteZone(id) {
      if (!confirm('Supprimer cette zone géographique ?')) return;
      try {
        const res = await window.melodi.api.delete(`/api/base/geo/zones?zone_id=${id}`);
        if (res && res.data && res.data.success) {
          this.loadZones();
        }
      } catch (e) {
        alert(e.message || 'Erreur');
      }
    },
  },

  mounted() {
    this.loadCountries();
  },

  template: { el: '#tpl-branch-geo' },
};
