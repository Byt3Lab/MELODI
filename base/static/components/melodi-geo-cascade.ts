// @ts-nocheck
/**
 * Composant Réutilisable MelodiJS : Sélection Géographique en Cascade (Pays -> Région -> Ville -> Zone)
 * Conforme aux standards AGENTS.md §8.5 & §8.6.
 */
export const MelodiGeoCascade = {
  name: 'MelodiGeoCascade',
  delimiters: ['[[', ']]'],
  props: {
    countryId: { type: String, default: '' },
    regionId: { type: [String, Number], default: '' },
    cityId: { type: String, default: '' },
    zoneId: { type: [String, Number], default: '' },
    disabled: { type: Boolean, default: false },
  },
  data() {
    return {
      selectedCountry: this.countryId || '',
      selectedRegion: this.regionId || '',
      selectedCity: this.cityId || '',
      selectedZone: this.zoneId || '',
      countries: [],
      regions: [],
      cities: [],
      zones: [],
      loadingCountries: false,
      loadingRegions: false,
      loadingCities: false,
      loadingZones: false,
    };
  },
  watch: {
    countryId(val) {
      if (val !== this.selectedCountry) {
        this.selectedCountry = val;
        this.loadRegions(val);
      }
    },
    regionId(val) {
      if (val !== this.selectedRegion) {
        this.selectedRegion = val;
        this.loadCities(val);
      }
    },
    cityId(val) {
      this.selectedCity = val;
    },
    zoneId(val) {
      this.selectedZone = val;
    },
  },
  methods: {
    async loadCountries() {
      this.loadingCountries = true;
      try {
        const res = await window.melodi.api.get('/api/base/geo/countries');
        if (res && res.data && res.data.data) {
          this.countries = res.data.data;
        }
      } catch (e) {
        console.warn('Erreur chargement pays', e);
      } finally {
        this.loadingCountries = false;
      }
    },
    async loadZones() {
      this.loadingZones = true;
      try {
        const res = await window.melodi.api.get('/api/base/geo/zones');
        if (res && res.data && res.data.data) {
          this.zones = res.data.data;
        }
      } catch (e) {
        console.warn('Erreur chargement zones', e);
      } finally {
        this.loadingZones = false;
      }
    },
    async loadRegions(countryCode) {
      this.regions = [];
      this.cities = [];
      if (!countryCode) return;
      this.loadingRegions = true;
      try {
        const res = await window.melodi.api.get(`/api/base/geo/countries/${encodeURIComponent(countryCode)}/regions`);
        if (res && res.data && res.data.data) {
          this.regions = res.data.data;
        }
      } catch (e) {
        console.warn('Erreur chargement régions', e);
      } finally {
        this.loadingRegions = false;
      }
    },
    async loadCities(regionId) {
      this.cities = [];
      if (!regionId) return;
      this.loadingCities = true;
      try {
        const res = await window.melodi.api.get(`/api/base/geo/regions/${encodeURIComponent(regionId)}/cities`);
        if (res && res.data && res.data.data) {
          this.cities = res.data.data;
        }
      } catch (e) {
        console.warn('Erreur chargement villes', e);
      } finally {
        this.loadingCities = false;
      }
    },
    onCountryChange() {
      this.selectedRegion = '';
      this.selectedCity = '';
      this.loadRegions(this.selectedCountry);
      this.emitChange();
    },
    onRegionChange() {
      this.selectedCity = '';
      this.loadCities(this.selectedRegion);
      this.emitChange();
    },
    onCityChange() {
      this.emitChange();
    },
    onZoneChange() {
      this.emitChange();
    },
    emitChange() {
      const payload = {
        country_id: this.selectedCountry,
        region_id: this.selectedRegion,
        city_id: this.selectedCity,
        zone_id: this.selectedZone,
      };
      if (typeof this.$emit === 'function') {
        this.$emit('change', payload);
      }
    },
  },
  mounted() {
    this.loadCountries();
    this.loadZones();
    if (this.selectedCountry) {
      this.loadRegions(this.selectedCountry);
    }
    if (this.selectedRegion) {
      this.loadCities(this.selectedRegion);
    }
  },
  template: `
    <div class="melodi-geo-cascade row g-3">
      <div class="col-md-3">
        <label class="form-label small fw-bold text-muted">Pays</label>
        <select class="ds-input w-100" v-model="selectedCountry" :disabled="disabled || loadingCountries" @change="onCountryChange">
          <option value="">-- Sélectionner un pays --</option>
          <option v-for="c in countries" :key="c.code_iso" :value="c.code_iso">
            [[ c.name ]] ([[ c.code_iso ]])
          </option>
        </select>
      </div>

      <div class="col-md-3">
        <label class="form-label small fw-bold text-muted">Région</label>
        <select class="ds-input w-100" v-model="selectedRegion" :disabled="disabled || !selectedCountry || loadingRegions" @change="onRegionChange">
          <option value="">-- Sélectionner une région --</option>
          <option v-for="r in regions" :key="r.id" :value="r.id">
            [[ r.name ]]
          </option>
        </select>
      </div>

      <div class="col-md-3">
        <label class="form-label small fw-bold text-muted">Ville</label>
        <select class="ds-input w-100" v-model="selectedCity" :disabled="disabled || !selectedRegion || loadingCities" @change="onCityChange">
          <option value="">-- Sélectionner une ville --</option>
          <option v-for="ci in cities" :key="ci.id" :value="ci.id">
            [[ ci.name ]]
          </option>
        </select>
      </div>

      <div class="col-md-3">
        <label class="form-label small fw-bold text-muted">Zone Commerciale</label>
        <select class="ds-input w-100" v-model="selectedZone" :disabled="disabled || loadingZones" @change="onZoneChange">
          <option value="">-- Aucune zone --</option>
          <option v-for="z in zones" :key="z.id" :value="z.id">
            [[ z.name ]]
          </option>
        </select>
      </div>
    </div>
  `,
};
