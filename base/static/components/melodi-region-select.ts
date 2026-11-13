// @ts-nocheck
/**
 * Composant Réutilisable MelodiJS : Sélecteur de Région (Region Select)
 * Conforme aux standards AGENTS.md §8.5 & §8.6.
 */
export const MelodiRegionSelect = {
  name: 'MelodiRegionSelect',
  delimiters: ['[[', ']]'],
  props: {
    modelValue: { type: [String, Number], default: '' },
    countryId: { type: String, default: '' },
    label: { type: String, default: 'Région / État' },
    showLabel: { type: Boolean, default: true },
    placeholder: { type: String, default: 'Sélectionner une région...' },
    disabled: { type: Boolean, default: false },
    searchable: { type: Boolean, default: true },
    cssClass: { type: String, default: '' },
  },
  data() {
    return {
      regions: [],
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
    countryId(newVal) {
      this.selected = '';
      this.loadRegions(newVal);
    },
  },
  computed: {
    filteredRegions() {
      if (!this.searchQuery) return this.regions;
      const q = this.searchQuery.toLowerCase().trim();
      return this.regions.filter((r) => (r.name || '').toLowerCase().includes(q));
    },
    selectedRegionObject() {
      return this.regions.find((r) => String(r.id || r.region_id) === String(this.selected)) || null;
    },
    displayLabel() {
      if (!this.selected) return this.placeholder;
      const r = this.selectedRegionObject;
      return r ? r.name : this.placeholder;
    },
  },
  methods: {
    async loadRegions(countryCode) {
      this.regions = [];
      const code = countryCode || this.countryId;
      if (!code) return;
      this.loading = true;
      this.loadError = false;
      try {
        const res = await window.melodi.api.get(`/api/base/geo/countries/${encodeURIComponent(code)}/regions`);
        const raw = (res && res.data && res.data.data) || (res && res.data) || (res && res.items) || [];
        this.regions = Array.isArray(raw) ? raw : (raw.items || []);
      } catch (e) {
        console.warn('[MelodiRegionSelect] Erreur chargement régions', e);
        this.loadError = true;
      } finally {
        this.loading = false;
      }
    },
    toggleDropdown() {
      if (this.disabled || this.loading || (!this.countryId && !this.regions.length)) return;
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
      this.$emit('change', this.selectedRegionObject);
    },
  },
  mounted() {
    if (this.countryId) {
      this.loadRegions(this.countryId);
    }
  },
  template: `
    <div :class="['melodi-filter-component melodi-region-select', cssClass]">
      <label v-if="showLabel" class="melodi-filter-label">
        <img src="/static_base_icons?name=map&fill=%23002a4e" alt="" style="width:14px;height:14px;" />
        <span>[[ label ]]</span>
      </label>

      <!-- Standard select fallback -->
      <div v-if="!searchable" class="position-relative">
        <select
          class="form-select ds-input"
          v-model="selected"
          :disabled="disabled || loading || (!countryId && !regions.length)"
          @change="$emit('update:modelValue', selected); $emit('change', selectedRegionObject)"
        >
          <option value="">-- [[ !countryId ? 'Sélectionner d\\'abord un pays' : placeholder ]] --</option>
          <option
            v-for="r in regions"
            :key="r.id || r.region_id"
            :value="r.id || r.region_id"
          >
            [[ r.name ]]
          </option>
        </select>
      </div>

      <!-- Searchable popover -->
      <div v-else class="position-relative">
        <button
          type="button"
          :class="['melodi-filter-trigger', isOpen ? 'is-open' : '']"
          :disabled="disabled || loading || (!countryId && !regions.length)"
          @click="toggleDropdown"
        >
          <span class="d-inline-flex align-items-center gap-2 text-truncate">
            <span v-if="loading" class="spinner-border spinner-border-sm text-primary" role="status"></span>
            <span :class="{'text-muted': !selected}">
              [[ !countryId ? 'Sélectionner d\\'abord un pays' : displayLabel ]]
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
              placeholder="Rechercher une région..."
              autofocus
            />
          </div>

          <div v-if="loading" class="melodi-filter-loading">
            <span class="spinner-border spinner-border-sm text-primary"></span>
            <span>Chargement des régions...</span>
          </div>

          <ul v-else class="melodi-filter-options-list">
            <li
              v-for="r in filteredRegions"
              :key="r.id || r.region_id"
              :class="['melodi-filter-option', String(selected) === String(r.id || r.region_id) ? 'is-selected' : '']"
              @click="selectSingle(r.id || r.region_id)"
            >
              <span>[[ r.name ]]</span>
              <img
                v-if="String(selected) === String(r.id || r.region_id)"
                src="/static_base_icons?name=check&fill=%23002a4e"
                style="width:14px;height:14px;"
              />
            </li>
            <li v-if="!filteredRegions.length" class="melodi-filter-empty">
              Aucune région trouvée
            </li>
          </ul>
        </div>
      </div>
    </div>
  `
};
