// @ts-nocheck
/**
 * Composant Réutilisable MelodiJS : Sélecteur de Pays (Country Select)
 * Conforme aux standards AGENTS.md §8.5 & §8.6.
 */
export const MelodiCountrySelect = {
  name: 'MelodiCountrySelect',
  delimiters: ['[[', ']]'],
  props: {
    modelValue: { type: [String, Array], default: '' },
    isMulti: { type: Boolean, default: false },
    allowAll: { type: Boolean, default: false },
    allLabel: { type: String, default: 'Tous les pays' },
    label: { type: String, default: 'Pays' },
    showLabel: { type: Boolean, default: true },
    placeholder: { type: String, default: 'Sélectionner un pays...' },
    disabled: { type: Boolean, default: false },
    searchable: { type: Boolean, default: true },
    cssClass: { type: String, default: '' },
  },
  data() {
    return {
      countries: [],
      loading: false,
      loadError: false,
      searchQuery: '',
      isOpen: false,
      selected: this.modelValue || (this.isMulti ? [] : ''),
    };
  },
  watch: {
    modelValue(val) {
      this.selected = val;
    },
  },
  computed: {
    filteredCountries() {
      if (!this.searchQuery) return this.countries;
      const q = this.searchQuery.toLowerCase().trim();
      return this.countries.filter((c) => {
        const name = (c.name || '').toLowerCase();
        const code = (c.code_iso || c.country_code || c.code || '').toLowerCase();
        return name.includes(q) || code.includes(q);
      });
    },
    selectedCountryObjects() {
      if (!this.isMulti) {
        return this.countries.find((c) => {
          const code = (c.code_iso || c.country_code || c.code || c.id || '');
          return String(code).toUpperCase() === String(this.selected).toUpperCase();
        }) || null;
      }
      const selArr = (Array.isArray(this.selected) ? this.selected : []).map((x) => String(x).toUpperCase());
      return this.countries.filter((c) => {
        const code = String(c.code_iso || c.country_code || c.code || c.id || '').toUpperCase();
        return selArr.includes(code);
      });
    },
    displayLabel() {
      if (!this.isMulti) {
        if (!this.selected) {
          return this.allowAll ? this.allLabel : this.placeholder;
        }
        const c = this.selectedCountryObjects;
        return c ? `${c.name} (${c.code_iso || c.country_code || c.code})` : this.placeholder;
      }
      const count = Array.isArray(this.selected) ? this.selected.length : 0;
      if (count === 0) {
        return this.allowAll ? this.allLabel : this.placeholder;
      }
      return `${count} pays sélectionné(s)`;
    },
  },
  methods: {
    async loadCountries() {
      this.loading = true;
      this.loadError = false;
      try {
        const res = await window.melodi.api.get('/api/base/geo/countries');
        const raw = (res && res.data && res.data.data) || (res && res.data) || (res && res.items) || [];
        this.countries = Array.isArray(raw) ? raw : (raw.items || []);
      } catch (e) {
        console.warn('[MelodiCountrySelect] Erreur chargement pays', e);
        this.loadError = true;
      } finally {
        this.loading = false;
      }
    },
    toggleDropdown() {
      if (this.disabled || this.loading) return;
      this.isOpen = !this.isOpen;
      if (this.isOpen) {
        this.searchQuery = '';
      }
    },
    closeDropdown() {
      this.isOpen = false;
    },
    selectSingle(code) {
      this.selected = code;
      this.isOpen = false;
      this.emitChange();
    },
    toggleMulti(code) {
      const codeStr = String(code).toUpperCase();
      let arr = Array.isArray(this.selected) ? [...this.selected] : [];
      const idx = arr.map((x) => String(x).toUpperCase()).indexOf(codeStr);
      if (idx > -1) {
        arr.splice(idx, 1);
      } else {
        arr.push(code);
      }
      this.selected = arr;
      this.emitChange();
    },
    removeChip(code) {
      if (!this.isMulti) {
        this.selected = '';
      } else {
        const codeStr = String(code).toUpperCase();
        this.selected = (this.selected || []).filter((x) => String(x).toUpperCase() !== codeStr);
      }
      this.emitChange();
    },
    emitChange() {
      this.$emit('update:modelValue', this.selected);
      this.$emit('change', this.selected);
    },
  },
  mounted() {
    this.loadCountries();
  },
  template: `
    <div :class="['melodi-filter-component melodi-country-select', cssClass]">
      <label v-if="showLabel" class="melodi-filter-label">
        <img src="/static_base_icons?name=language&fill=%23002a4e" alt="" style="width:14px;height:14px;" />
        <span>[[ label ]]</span>
      </label>

      <!-- Fallback standard HTML select -->
      <div v-if="!searchable && !isMulti" class="position-relative">
        <select
          class="form-select ds-input"
          v-model="selected"
          :disabled="disabled || loading"
          @change="emitChange"
        >
          <option v-if="allowAll" value="">[[ allLabel ]]</option>
          <option v-else value="">-- [[ placeholder ]] --</option>
          <option
            v-for="c in countries"
            :key="c.code_iso || c.country_code || c.code || c.id"
            :value="c.code_iso || c.country_code || c.code"
          >
            [[ c.name ]] ([[ c.code_iso || c.country_code || c.code ]])
          </option>
        </select>
      </div>

      <!-- Interactive Searchable Popover -->
      <div v-else class="position-relative">
        <button
          type="button"
          :class="['melodi-filter-trigger', isOpen ? 'is-open' : '']"
          :disabled="disabled || loading"
          @click="toggleDropdown"
        >
          <span class="d-inline-flex align-items-center gap-2 text-truncate">
            <span v-if="loading" class="spinner-border spinner-border-sm text-primary" role="status"></span>
            <span :class="{'text-muted': !selected || (Array.isArray(selected) && !selected.length)}">
              [[ displayLabel ]]
            </span>
          </span>
          <img src="/static_base_icons?name=arrow_drop_down" alt="" style="width:16px;height:16px;opacity:0.6;" />
        </button>

        <div v-if="isOpen" class="melodi-filter-popover shadow-sm">
          <div v-if="searchable" class="melodi-filter-search-box">
            <img src="/static_base_icons?name=search" class="search-icon" alt="" />
            <input
              type="text"
              class="melodi-filter-search-input"
              v-model="searchQuery"
              placeholder="Rechercher un pays..."
              autofocus
            />
          </div>

          <div v-if="loading" class="melodi-filter-loading">
            <span class="spinner-border spinner-border-sm text-primary"></span>
            <span>Chargement des pays...</span>
          </div>

          <div v-else-if="loadError" class="p-2 text-center text-danger small">
            <div>Erreur de chargement des pays.</div>
            <button type="button" class="btn btn-sm btn-link p-0" @click="loadCountries">Réessayer</button>
          </div>

          <ul v-else class="melodi-filter-options-list">
            <li
              v-if="allowAll && !isMulti"
              :class="['melodi-filter-option', !selected ? 'is-selected' : '']"
              @click="selectSingle('')"
            >
              <span>[[ allLabel ]]</span>
              <img v-if="!selected" src="/static_base_icons?name=check&fill=%23002a4e" style="width:14px;height:14px;" />
            </li>

            <li
              v-for="c in filteredCountries"
              :key="c.code_iso || c.country_code || c.code || c.id"
              :class="[
                'melodi-filter-option',
                isMulti
                  ? ((selected || []).map((x) => String(x).toUpperCase()).includes(String(c.code_iso || c.country_code || c.code).toUpperCase()) ? 'is-selected' : '')
                  : (String(selected).toUpperCase() === String(c.code_iso || c.country_code || c.code).toUpperCase() ? 'is-selected' : '')
              ]"
              @click="isMulti ? toggleMulti(c.code_iso || c.country_code || c.code) : selectSingle(c.code_iso || c.country_code || c.code)"
            >
              <span class="d-inline-flex align-items-center gap-2">
                <input
                  v-if="isMulti"
                  type="checkbox"
                  class="form-check-input mt-0"
                  :checked="(selected || []).map((x) => String(x).toUpperCase()).includes(String(c.code_iso || c.country_code || c.code).toUpperCase())"
                  @click.stop
                  @change="toggleMulti(c.code_iso || c.country_code || c.code)"
                />
                <span>
                  <strong class="me-1">[[ c.code_iso || c.country_code || c.code ]]</strong>
                  <span>[[ c.name ]]</span>
                </span>
              </span>
              <img
                v-if="!isMulti && String(selected).toUpperCase() === String(c.code_iso || c.country_code || c.code).toUpperCase()"
                src="/static_base_icons?name=check&fill=%23002a4e"
                style="width:14px;height:14px;"
              />
            </li>

            <li v-if="!filteredCountries.length" class="melodi-filter-empty">
              Aucun pays trouvé
            </li>
          </ul>

          <div v-if="isMulti" class="pt-2 mt-2 border-top d-flex justify-content-end">
            <button type="button" class="btn btn-sm btn-primary py-0 px-2" @click="closeDropdown">
              Terminer
            </button>
          </div>
        </div>
      </div>

      <!-- Multi-select chips -->
      <div v-if="isMulti && selectedCountryObjects && selectedCountryObjects.length" class="melodi-filter-chips">
        <span
          v-for="c in selectedCountryObjects"
          :key="c.code_iso || c.country_code || c.code"
          class="melodi-filter-chip"
        >
          <span>[[ c.name ]] ([[ c.code_iso || c.country_code || c.code ]])</span>
          <span class="chip-remove" @click.stop="removeChip(c.code_iso || c.country_code || c.code)">&times;</span>
        </span>
      </div>
    </div>
  `
};
