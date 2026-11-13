// @ts-nocheck
/**
 * Composant Réutilisable MelodiJS : Sélecteur d'Agence(s)
 * Conforme aux standards AGENTS.md §8.5 & §8.6.
 */
export const MelodiBranchSelect = {
  name: 'MelodiBranchSelect',
  delimiters: ['[[', ']]'],
  props: {
    modelValue: { type: [String, Array], default: '' },
    isMulti: { type: Boolean, default: false },
    allowAll: { type: Boolean, default: false },
    allLabel: { type: String, default: 'Toutes les agences' },
    label: { type: String, default: 'Agence' },
    showLabel: { type: Boolean, default: true },
    placeholder: { type: String, default: 'Sélectionner une agence...' },
    disabled: { type: Boolean, default: false },
    searchable: { type: Boolean, default: true },
    cssClass: { type: String, default: '' },
  },
  data() {
    return {
      branches: [],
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
    filteredBranches() {
      if (!this.searchQuery) return this.branches;
      const q = this.searchQuery.toLowerCase().trim();
      return this.branches.filter((b) => {
        const name = (b.name || '').toLowerCase();
        const code = (b.code || '').toLowerCase();
        return name.includes(q) || code.includes(q);
      });
    },
    selectedBranchObjects() {
      if (!this.isMulti) {
        return this.branches.find((b) => String(b.branch_id || b.id) === String(this.selected)) || null;
      }
      const selArr = Array.isArray(this.selected) ? this.selected.map(String) : [];
      return this.branches.filter((b) => selArr.includes(String(b.branch_id || b.id)));
    },
    displayLabel() {
      if (!this.isMulti) {
        if (!this.selected) {
          return this.allowAll ? this.allLabel : this.placeholder;
        }
        const b = this.selectedBranchObjects;
        return b ? `${b.name} (${b.code || b.branch_id || b.id})` : this.placeholder;
      }
      const count = Array.isArray(this.selected) ? this.selected.length : 0;
      if (count === 0) {
        return this.allowAll ? this.allLabel : this.placeholder;
      }
      return `${count} agence(s) sélectionnée(s)`;
    },
  },
  methods: {
    async loadBranches() {
      this.loading = true;
      this.loadError = false;
      try {
        const res = await window.melodi.api.get('/api/base/branches?per_page=100');
        const raw = (res && res.data && (res.data.items || res.data.data)) || (res && res.data) || (res && res.items) || [];
        this.branches = Array.isArray(raw) ? raw : (raw.items || []);
      } catch (e) {
        console.warn('[MelodiBranchSelect] Erreur chargement branches', e);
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
    selectSingle(val) {
      this.selected = val;
      this.isOpen = false;
      this.emitChange();
    },
    toggleMulti(branchId) {
      const idStr = String(branchId);
      let arr = Array.isArray(this.selected) ? [...this.selected] : [];
      const idx = arr.map(String).indexOf(idStr);
      if (idx > -1) {
        arr.splice(idx, 1);
      } else {
        arr.push(branchId);
      }
      this.selected = arr;
      this.emitChange();
    },
    removeChip(branchId) {
      if (!this.isMulti) {
        this.selected = '';
      } else {
        const idStr = String(branchId);
        this.selected = (this.selected || []).filter((id) => String(id) !== idStr);
      }
      this.emitChange();
    },
    emitChange() {
      this.$emit('update:modelValue', this.selected);
      this.$emit('change', this.selected);
    },
  },
  mounted() {
    this.loadBranches();
  },
  template: `
    <div :class="['melodi-filter-component melodi-branch-select', cssClass]">
      <label v-if="showLabel" class="melodi-filter-label">
        <img src="/static_base_icons?name=store&fill=%23002a4e" alt="" style="width:14px;height:14px;" />
        <span>[[ label ]]</span>
      </label>

      <!-- Standard HTML fallback select for straightforward forms -->
      <div v-if="!searchable && !isMulti" class="position-relative">
        <select
          class="form-select ds-input"
          v-model="selected"
          :disabled="disabled || loading"
          @change="emitChange"
        >
          <option v-if="allowAll" value="">[[ allLabel ]]</option>
          <option v-else value="">-- [[ placeholder ]] --</option>
          <option v-for="b in branches" :key="b.branch_id || b.id" :value="b.branch_id || b.id">
            [[ b.name ]] ([[ b.code || b.branch_id || b.id ]])
          </option>
        </select>
      </div>

      <!-- Rich Interactive Popover Select (Searchable + Multi-Select Support) -->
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

        <!-- Dropdown Popover -->
        <div v-if="isOpen" class="melodi-filter-popover shadow-sm">
          <div v-if="searchable" class="melodi-filter-search-box">
            <img src="/static_base_icons?name=search" class="search-icon" alt="" />
            <input
              type="text"
              class="melodi-filter-search-input"
              v-model="searchQuery"
              placeholder="Filtrer par nom ou code..."
              autofocus
            />
          </div>

          <div v-if="loading" class="melodi-filter-loading">
            <span class="spinner-border spinner-border-sm text-primary"></span>
            <span>Chargement des agences...</span>
          </div>

          <div v-else-if="loadError" class="p-2 text-center text-danger small">
            <div>Erreur de chargement.</div>
            <button type="button" class="btn btn-sm btn-link p-0" @click="loadBranches">Réessayer</button>
          </div>

          <ul v-else class="melodi-filter-options-list">
            <!-- Option 'Toutes les agences' -->
            <li
              v-if="allowAll && !isMulti"
              :class="['melodi-filter-option', !selected ? 'is-selected' : '']"
              @click="selectSingle('')"
            >
              <span>[[ allLabel ]]</span>
              <img v-if="!selected" src="/static_base_icons?name=check&fill=%23002a4e" style="width:14px;height:14px;" />
            </li>

            <li
              v-for="b in filteredBranches"
              :key="b.branch_id || b.id"
              :class="[
                'melodi-filter-option',
                isMulti 
                  ? ((selected || []).map(String).includes(String(b.branch_id || b.id)) ? 'is-selected' : '') 
                  : (String(selected) === String(b.branch_id || b.id) ? 'is-selected' : '')
              ]"
              @click="isMulti ? toggleMulti(b.branch_id || b.id) : selectSingle(b.branch_id || b.id)"
            >
              <span class="d-inline-flex align-items-center gap-2">
                <input
                  v-if="isMulti"
                  type="checkbox"
                  class="form-check-input mt-0"
                  :checked="(selected || []).map(String).includes(String(b.branch_id || b.id))"
                  @click.stop
                  @change="toggleMulti(b.branch_id || b.id)"
                />
                <span>[[ b.name ]] <span class="text-muted small">([[ b.code || b.branch_id || b.id ]])</span></span>
              </span>
              <img
                v-if="!isMulti && String(selected) === String(b.branch_id || b.id)"
                src="/static_base_icons?name=check&fill=%23002a4e"
                style="width:14px;height:14px;"
              />
            </li>

            <li v-if="!filteredBranches.length" class="melodi-filter-empty">
              Aucune agence trouvée
            </li>
          </ul>

          <div v-if="isMulti" class="pt-2 mt-2 border-top d-flex justify-content-end">
            <button type="button" class="btn btn-sm btn-primary py-0 px-2" @click="closeDropdown">
              Terminer
            </button>
          </div>
        </div>
      </div>

      <!-- Multi-select chips display -->
      <div v-if="isMulti && selectedBranchObjects && selectedBranchObjects.length" class="melodi-filter-chips">
        <span
          v-for="b in selectedBranchObjects"
          :key="b.branch_id || b.id"
          class="melodi-filter-chip"
        >
          <span>[[ b.name ]]</span>
          <span class="chip-remove" @click.stop="removeChip(b.branch_id || b.id)">&times;</span>
        </span>
      </div>
    </div>
  `
};
