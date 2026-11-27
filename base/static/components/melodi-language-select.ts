// @ts-nocheck
/**
 * Composant Réutilisable MelodiJS : Sélecteur de Langue(s)
 * Conforme aux standards AGENTS.md §8.5 & §8.6.
 */
export const MelodiLanguageSelect = {
  name: 'MelodiLanguageSelect',
  delimiters: ['[[', ']]'],
  props: {
    modelValue: { type: [String, Array], default: '' },
    isMulti: { type: Boolean, default: false },
    mode: { type: String, default: 'installed' }, // 'installed' | 'all'
    allowAll: { type: Boolean, default: false },
    allLabel: { type: String, default: 'Toutes les langues' },
    label: { type: String, default: 'Langue' },
    showLabel: { type: Boolean, default: true },
    placeholder: { type: String, default: 'Sélectionner une langue...' },
    disabled: { type: Boolean, default: false },
    searchable: { type: Boolean, default: true },
    autoSwitch: { type: Boolean, default: false }, // Switch active session language on change
    cssClass: { type: String, default: '' },
  },
  data() {
    return {
      languages: [],
      currentLang: 'fr',
      defaultLang: 'fr',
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
    filteredLanguages() {
      if (!this.searchQuery) return this.languages;
      const q = this.searchQuery.toLowerCase().trim();
      return this.languages.filter((l) => {
        const name = (l.name || l.display_name || '').toLowerCase();
        const nativeName = (l.native_name || '').toLowerCase();
        const code = (l.code || '').toLowerCase();
        return name.includes(q) || nativeName.includes(q) || code.includes(q);
      });
    },
    selectedLanguageObjects() {
      if (!this.isMulti) {
        return this.languages.find((l) => String(l.code).toLowerCase() === String(this.selected).toLowerCase()) || null;
      }
      const selArr = (Array.isArray(this.selected) ? this.selected : []).map((x) => String(x).toLowerCase());
      return this.languages.filter((l) => selArr.includes(String(l.code).toLowerCase()));
    },
    displayLabel() {
      if (!this.isMulti) {
        if (!this.selected) {
          return this.allowAll ? this.allLabel : this.placeholder;
        }
        const l = this.selectedLanguageObjects;
        return l ? `${l.flag || '🌐'} ${l.name || l.display_name || l.code}` : this.placeholder;
      }
      const count = Array.isArray(this.selected) ? this.selected.length : 0;
      if (count === 0) {
        return this.allowAll ? this.allLabel : this.placeholder;
      }
      return `${count} langue(s) sélectionnée(s)`;
    },
  },
  methods: {
    async loadLanguages() {
      this.loading = true;
      this.loadError = false;
      try {
        const endpoint = this.mode === 'all' ? '/api/base/languages/all' : '/api/base/languages';
        const res = await window.melodi.api.get(endpoint);
        if (res && res.data) {
          if (this.mode === 'all') {
            this.languages = Array.isArray(res.data.data) ? res.data.data : (Array.isArray(res.data) ? res.data : []);
          } else {
            const dataObj = res.data.data || res.data;
            this.languages = dataObj.languages || (Array.isArray(dataObj) ? dataObj : []);
            this.currentLang = dataObj.current_lang || this.currentLang;
            this.defaultLang = dataObj.default_lang || this.defaultLang;
            if (!this.selected && !this.allowAll && !this.isMulti) {
              this.selected = this.currentLang;
            }
          }
        }
      } catch (e) {
        console.warn('[MelodiLanguageSelect] Erreur chargement langues', e);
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
    async selectSingle(code) {
      this.selected = code;
      this.isOpen = false;
      this.emitChange();

      if (this.autoSwitch && code) {
        try {
          await window.melodi.api.post('/api/base/languages/switch', { lang: code });
          window.location.reload();
        } catch (err) {
          console.error('[MelodiLanguageSelect] Erreur switch langue', err);
        }
      }
    },
    toggleMulti(code) {
      const codeStr = String(code).toLowerCase();
      let arr = Array.isArray(this.selected) ? [...this.selected] : [];
      const idx = arr.map((x) => String(x).toLowerCase()).indexOf(codeStr);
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
        const codeStr = String(code).toLowerCase();
        this.selected = (this.selected || []).filter((x) => String(x).toLowerCase() !== codeStr);
      }
      this.emitChange();
    },
    emitChange() {
      this.$emit('update:modelValue', this.selected);
      this.$emit('change', this.selected);
    },
  },
  mounted() {
    this.loadLanguages();
  },
  template: `
    <div :class="['melodi-filter-component melodi-language-select', cssClass]">
      <label v-if="showLabel" class="melodi-filter-label">
        <img src="/static_base_icons?name=translate&fill=%23002a4e" alt="" style="width:14px;height:14px;" />
        <span>[[ label ]]</span>
      </label>

      <!-- Standard HTML fallback select -->
      <div v-if="!searchable && !isMulti" class="position-relative">
        <select
          class="form-select ds-input"
          v-model="selected"
          :disabled="disabled || loading"
          @change="selectSingle(selected)"
        >
          <option v-if="allowAll" value="">[[ allLabel ]]</option>
          <option v-else value="">-- [[ placeholder ]] --</option>
          <option
            v-for="l in languages"
            :key="l.code"
            :value="l.code"
          >
            [[ l.flag || '🌐' ]] [[ l.name || l.display_name || l.code ]] ([[ l.code ]])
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
              placeholder="Rechercher une langue..."
              autofocus
            />
          </div>

          <div v-if="loading" class="melodi-filter-loading">
            <span class="spinner-border spinner-border-sm text-primary"></span>
            <span>Chargement des langues...</span>
          </div>

          <div v-else-if="loadError" class="p-2 text-center text-danger small">
            <div>Erreur de chargement des langues.</div>
            <button type="button" class="btn btn-sm btn-link p-0" @click="loadLanguages">Réessayer</button>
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
              v-for="l in filteredLanguages"
              :key="l.code"
              :class="[
                'melodi-filter-option',
                isMulti
                  ? ((selected || []).map((x) => String(x).toLowerCase()).includes(String(l.code).toLowerCase()) ? 'is-selected' : '')
                  : (String(selected).toLowerCase() === String(l.code).toLowerCase() ? 'is-selected' : '')
              ]"
              @click="isMulti ? toggleMulti(l.code) : selectSingle(l.code)"
            >
              <span class="d-inline-flex align-items-center gap-2">
                <input
                  v-if="isMulti"
                  type="checkbox"
                  class="form-check-input mt-0"
                  :checked="(selected || []).map((x) => String(x).toLowerCase()).includes(String(l.code).toLowerCase())"
                  @click.stop
                  @change="toggleMulti(l.code)"
                />
                <span style="font-size: 1.1rem; line-height: 1;">[[ l.flag || '🌐' ]]</span>
                <span>
                  <strong>[[ l.name || l.display_name || l.code ]]</strong>
                  <span class="text-muted small ms-1">([[ l.code ]])</span>
                  <span v-if="l.native_name && l.native_name !== l.name" class="text-muted small ms-1">
                    — [[ l.native_name ]]
                  </span>
                </span>
              </span>
              <img
                v-if="!isMulti && String(selected).toLowerCase() === String(l.code).toLowerCase()"
                src="/static_base_icons?name=check&fill=%23002a4e"
                style="width:14px;height:14px;"
              />
            </li>

            <li v-if="!filteredLanguages.length" class="melodi-filter-empty">
              Aucune langue trouvée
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
      <div v-if="isMulti && selectedLanguageObjects && selectedLanguageObjects.length" class="melodi-filter-chips">
        <span
          v-for="l in selectedLanguageObjects"
          :key="l.code"
          class="melodi-filter-chip"
        >
          <span>[[ l.flag || '🌐' ]] [[ l.name || l.display_name || l.code ]]</span>
          <span class="chip-remove" @click.stop="removeChip(l.code)">&times;</span>
        </span>
      </div>
    </div>
  `
};
