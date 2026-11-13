// @ts-nocheck
/**
 * Composant Réutilisable MelodiJS : Sélecteur de Ville (City Select)
 * Conforme aux standards AGENTS.md §8.5 & §8.6.
 */
export const MelodiCitySelect = {
  name: 'MelodiCitySelect',
  delimiters: ['[[', ']]'],
  props: {
    modelValue: { type: [String, Number], default: '' },
    regionId: { type: [String, Number], default: '' },
    label: { type: String, default: 'Ville' },
    showLabel: { type: Boolean, default: true },
    placeholder: { type: String, default: 'Sélectionner une ville...' },
    disabled: { type: Boolean, default: false },
    searchable: { type: Boolean, default: true },
    cssClass: { type: String, default: '' },
  },
  data() {
    return {
      cities: [],
      loading: false,
      loadError: false,
      searchQuery: '',
      isOpen: false,
      selected: this.modelValue || '',
    };
  },
  watch: {
    modelValue(val) {
      this.selected = val;
    },
    regionId(newVal) {
      this.selected = '';
      this.loadCities(newVal);
    },
  },
  computed: {
    filteredCities() {
      if (!this.searchQuery) return this.cities;
      const q = this.searchQuery.toLowerCase().trim();
      return this.cities.filter((c) => (c.name || '').toLowerCase().includes(q));
    },
    selectedCityObject() {
      return this.cities.find((c) => String(c.id || c.city_id) === String(this.selected)) || null;
    },
    displayLabel() {
      if (!this.selected) return this.placeholder;
      const c = this.selectedCityObject;
      return c ? c.name : this.placeholder;
    },
  },
  methods: {
    async loadCities(regId) {
      this.cities = [];
      const id = regId || this.regionId;
      if (!id) return;
      this.loading = true;
      this.loadError = false;
      try {
        const res = await window.melodi.api.get(`/api/base/geo/regions/${encodeURIComponent(id)}/cities`);
        const raw = (res && res.data && res.data.data) || (res && res.data) || (res && res.items) || [];
        this.cities = Array.isArray(raw) ? raw : (raw.items || []);
      } catch (e) {
        console.warn('[MelodiCitySelect] Erreur chargement villes', e);
        this.loadError = true;
      } finally {
        this.loading = false;
      }
    },
    toggleDropdown() {
      if (this.disabled || this.loading || (!this.regionId && !this.cities.length)) return;
      this.isOpen = !this.isOpen;
      if (this.isOpen) {
        this.searchQuery = '';
      }
    },
    closeDropdown() {
      this.isOpen = false;
    },
    selectSingle(id) {
      this.selected = id;
      this.isOpen = false;
      this.$emit('update:modelValue', this.selected);
      this.$emit('change', this.selectedCityObject);
    },
  },
  mounted() {
    if (this.regionId) {
      this.loadCities(this.regionId);
    }
  },
  template: `
    <div :class="['melodi-filter-component melodi-city-select', cssClass]">
      <label v-if="showLabel" class="melodi-filter-label">
        <img src="/static_base_icons?name=location_city&fill=%23002a4e" alt="" style="width:14px;height:14px;" />
        <span>[[ label ]]</span>
      </label>

      <!-- Standard select fallback -->
      <div v-if="!searchable" class="position-relative">
        <select
          class="form-select ds-input"
          v-model="selected"
          :disabled="disabled || loading || (!regionId && !cities.length)"
          @change="$emit('update:modelValue', selected); $emit('change', selectedCityObject)"
        >
          <option value="">-- [[ !regionId ? 'Sélectionner d\\'abord une région' : placeholder ]] --</option>
          <option
            v-for="c in cities"
            :key="c.id || c.city_id"
            :value="c.id || c.city_id"
          >
            [[ c.name ]]
          </option>
        </select>
      </div>

      <!-- Searchable popover -->
      <div v-else class="position-relative">
        <button
          type="button"
          :class="['melodi-filter-trigger', isOpen ? 'is-open' : '']"
          :disabled="disabled || loading || (!regionId && !cities.length)"
          @click="toggleDropdown"
        >
          <span class="d-inline-flex align-items-center gap-2 text-truncate">
            <span v-if="loading" class="spinner-border spinner-border-sm text-primary" role="status"></span>
            <span :class="{'text-muted': !selected}">
              [[ !regionId ? 'Sélectionner d\\'abord une région' : displayLabel ]]
            </span>
          </span>
          <img src="/static_base_icons?name=arrow_drop_down" alt="" style="width:16px;height:16px;opacity:0.6;" />
        </button>

        <div v-if="isOpen" class="melodi-filter-popover shadow-sm">
          <div class="melodi-filter-search-box">
            <img src="/static_base_icons?name=search" class="search-icon" alt="" />
            <input
              type="text"
              class="melodi-filter-search-input"
              v-model="searchQuery"
              placeholder="Rechercher une ville..."
              autofocus
            />
          </div>

          <div v-if="loading" class="melodi-filter-loading">
            <span class="spinner-border spinner-border-sm text-primary"></span>
            <span>Chargement des villes...</span>
          </div>

          <ul v-else class="melodi-filter-options-list">
            <li
              v-for="c in filteredCities"
              :key="c.id || c.city_id"
              :class="['melodi-filter-option', String(selected) === String(c.id || c.city_id) ? 'is-selected' : '']"
              @click="selectSingle(c.id || c.city_id)"
            >
              <span>[[ c.name ]]</span>
              <img
                v-if="String(selected) === String(c.id || c.city_id)"
                src="/static_base_icons?name=check&fill=%23002a4e"
                style="width:14px;height:14px;"
              />
            </li>
            <li v-if="!filteredCities.length" class="melodi-filter-empty">
              Aucune ville trouvée
            </li>
          </ul>
        </div>
      </div>
    </div>
  `
};
