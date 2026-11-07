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
    label: { type: String, default: 'Agence' },
    showLabel: { type: Boolean, default: true },
    disabled: { type: Boolean, default: false },
  },
  data() {
    return {
      branches: [],
      loading: false,
      selected: this.modelValue || (this.isMulti ? [] : ''),
    };
  },
  watch: {
    modelValue(val) {
      this.selected = val;
    },
  },
  methods: {
    async loadBranches() {
      this.loading = true;
      try {
        const res = await window.melodi.api.get('/api/base/branches?per_page=100');
        if (res && res.data && res.data.data) {
          this.branches = res.data.data.items || res.data.data;
        }
      } catch (e) {
        console.warn('Erreur chargement branches', e);
      } finally {
        this.loading = false;
      }
    },
    onChange() {
      this.$emit('update:modelValue', this.selected);
      this.$emit('change', this.selected);
    },
  },
  mounted() {
    this.loadBranches();
  },
  template: `
    <div class="melodi-branch-select">
      <label v-if="showLabel" class="form-label small text-muted mb-1">[[ label ]]</label>
      <select 
        v-if="!isMulti"
        class="form-select ds-input"
        v-model="selected"
        :disabled="disabled || loading"
        @change="onChange"
      >
        <option v-if="allowAll" value="">Toutes les agences</option>
        <option v-else value="">-- Sélectionner une agence --</option>
        <option v-for="b in branches" :key="b.id" :value="b.id">
          [[ b.name ]] ([[ b.code || b.id ]])
        </option>
      </select>

      <div v-else class="branch-multi-select p-2 border rounded ds-card bg-light">
        <div v-for="b in branches" :key="b.id" class="form-check">
          <input 
            class="form-check-input" 
            type="checkbox" 
            :value="b.id" 
            v-model="selected"
            :id="'branch-chk-' + b.id"
            @change="onChange"
          >
          <label class="form-check-label small" :for="'branch-chk-' + b.id">
            [[ b.name ]]
          </label>
        </div>
      </div>
    </div>
  `
};
