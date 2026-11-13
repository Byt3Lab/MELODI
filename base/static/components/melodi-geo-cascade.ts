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
    cityId: { type: [String, Number], default: '' },
    zoneId: { type: [String, Number], default: '' },
    scope: { type: String, default: 'location' }, // 'country' | 'region' | 'city' | 'location' | 'all'
    showZone: { type: Boolean, default: false },
    disabled: { type: Boolean, default: false },
    layout: { type: String, default: 'grid' }, // 'grid' | 'inline' | 'stacked'
    cssClass: { type: String, default: '' },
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
        this.selectedCountry = val || '';
        this.loadRegions(val);
      }
    },
    regionId(val) {
      if (val !== this.selectedRegion) {
        this.selectedRegion = val || '';
        this.loadCities(val);
      }
    },
    cityId(val) {
      this.selectedCity = val || '';
    },
    zoneId(val) {
      this.selectedZone = val || '';
    },
  },
  methods: {
    async loadCountries() {
      this.loadingCountries = true;
      try {
        const res = await window.melodi.api.get('/api/base/geo/countries');
        const raw = (res && res.data && res.data.data) || (res && res.data) || (res && res.items) || [];
        this.countries = Array.isArray(raw) ? raw : (raw.items || []);
      } catch (e) {
        console.warn('[MelodiGeoCascade] Erreur chargement pays', e);
      } finally {
        this.loadingCountries = false;
      }
    },
    async loadZones() {
      if (!this.showZone && this.scope !== 'all') return;
      this.loadingZones = true;
      try {
        const res = await window.melodi.api.get('/api/base/geo/zones');
        const raw = (res && res.data && res.data.data) || (res && res.data) || (res && res.items) || [];
        this.zones = Array.isArray(raw) ? raw : (raw.items || []);
      } catch (e) {
        console.warn('[MelodiGeoCascade] Erreur chargement zones', e);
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
        const raw = (res && res.data && res.data.data) || (res && res.data) || (res && res.items) || [];
        this.regions = Array.isArray(raw) ? raw : (raw.items || []);
      } catch (e) {
        console.warn('[MelodiGeoCascade] Erreur chargement régions', e);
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
        const raw = (res && res.data && res.data.data) || (res && res.data) || (res && res.items) || [];
        this.cities = Array.isArray(raw) ? raw : (raw.items || []);
      } catch (e) {
        console.warn('[MelodiGeoCascade] Erreur chargement villes', e);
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
      const countryObj = this.countries.find((c) => (c.code_iso || c.country_code || c.code) === this.selectedCountry) || null;
      const regionObj = this.regions.find((r) => String(r.id || r.region_id) === String(this.selectedRegion)) || null;
      const cityObj = this.cities.find((ct) => String(ct.id || ct.city_id) === String(this.selectedCity)) || null;

      const payload = {
        country_id: this.selectedCountry,
        region_id: this.selectedRegion,
        city_id: this.selectedCity,
        zone_id: this.selectedZone,
        country: countryObj,
        region: regionObj,
        city: cityObj,
      };

      if (typeof this.$emit === 'function') {
        this.$emit('update:countryId', this.selectedCountry);
        this.$emit('update:regionId', this.selectedRegion);
        this.$emit('update:cityId', this.selectedCity);
        this.$emit('update:zoneId', this.selectedZone);
        this.$emit('change', payload);
      }
    },
  },
  mounted() {
    this.loadCountries();
    if (this.showZone || this.scope === 'all') {
      this.loadZones();
    }
    if (this.selectedCountry) {
      this.loadRegions(this.selectedCountry);
    }
    if (this.selectedRegion) {
      this.loadCities(this.selectedRegion);
    }
  },
  template: `
    <div :class="['melodi-geo-cascade', cssClass]">
      <div class="row g-3">
        <!-- 1. PAYS -->
        <div :class="scope === 'country' ? 'col-12' : (scope === 'region' ? 'col-md-6' : 'col-md-4 col-sm-6')">
          <label class="form-label small fw-semibold text-muted mb-1 d-flex align-items-center gap-1">
            <img src="/static_base_icons?name=language&fill=%23002a4e" alt="" style="width:14px;height:14px;" />
            <span>Pays</span>
            <span v-if="loadingCountries" class="spinner-border spinner-border-sm text-primary ms-1"></span>
          </label>
          <select
            class="form-select ds-input"
            v-model="selectedCountry"
            :disabled="disabled || loadingCountries"
            @change="onCountryChange"
          >
            <option value="">-- Sélectionner un pays --</option>
            <option
              v-for="c in countries"
              :key="c.code_iso || c.country_code || c.code || c.id"
              :value="c.code_iso || c.country_code || c.code"
            >
              [[ c.name ]] ([[ c.code_iso || c.country_code || c.code ]])
            </option>
          </select>
        </div>

        <!-- 2. REGION -->
        <div
          v-if="scope !== 'country'"
          :class="scope === 'region' ? 'col-md-6' : 'col-md-4 col-sm-6'"
        >
          <label class="form-label small fw-semibold text-muted mb-1 d-flex align-items-center gap-1">
            <img src="/static_base_icons?name=map&fill=%23002a4e" alt="" style="width:14px;height:14px;" />
            <span>Région / État</span>
            <span v-if="loadingRegions" class="spinner-border spinner-border-sm text-primary ms-1"></span>
          </label>
          <select
            class="form-select ds-input"
            v-model="selectedRegion"
            :disabled="disabled || !selectedCountry || loadingRegions"
            @change="onRegionChange"
          >
            <option value="">
              [[ !selectedCountry ? '-- Sélectionner d\\'abord un pays --' : '-- Sélectionner une région --' ]]
            </option>
            <option
              v-for="r in regions"
              :key="r.id || r.region_id"
              :value="r.id || r.region_id"
            >
              [[ r.name ]]
            </option>
          </select>
        </div>

        <!-- 3. VILLE -->
        <div
          v-if="scope === 'city' || scope === 'location' || scope === 'all'"
          class="col-md-4 col-sm-6"
        >
          <label class="form-label small fw-semibold text-muted mb-1 d-flex align-items-center gap-1">
            <img src="/static_base_icons?name=location_city&fill=%23002a4e" alt="" style="width:14px;height:14px;" />
            <span>Ville</span>
            <span v-if="loadingCities" class="spinner-border spinner-border-sm text-primary ms-1"></span>
          </label>
          <select
            class="form-select ds-input"
            v-model="selectedCity"
            :disabled="disabled || !selectedRegion || loadingCities"
            @change="onCityChange"
          >
            <option value="">
              [[ !selectedRegion ? '-- Sélectionner d\\'abord une région --' : '-- Sélectionner une ville --' ]]
            </option>
            <option
              v-for="ct in cities"
              :key="ct.id || ct.city_id"
              :value="ct.id || ct.city_id"
            >
              [[ ct.name ]]
            </option>
          </select>
        </div>

        <!-- 4. ZONE OPTIONNELLE -->
        <div
          v-if="showZone || scope === 'all'"
          class="col-md-4 col-sm-6"
        >
          <label class="form-label small fw-semibold text-muted mb-1 d-flex align-items-center gap-1">
            <img src="/static_base_icons?name=explore&fill=%23002a4e" alt="" style="width:14px;height:14px;" />
            <span>Zone Géographique</span>
            <span v-if="loadingZones" class="spinner-border spinner-border-sm text-primary ms-1"></span>
          </label>
          <select
            class="form-select ds-input"
            v-model="selectedZone"
            :disabled="disabled || loadingZones"
            @change="onZoneChange"
          >
            <option value="">-- Sélectionner une zone --</option>
            <option
              v-for="z in zones"
              :key="z.id || z.zone_id"
              :value="z.id || z.zone_id"
            >
              [[ z.name ]]
            </option>
          </select>
        </div>
      </div>
    </div>
  `
};
