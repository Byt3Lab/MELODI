const a={name:"MelodiBranchSelect",delimiters:["[[","]]"],props:{modelValue:{type:[String,Array],default:""},isMulti:{type:Boolean,default:!1},allowAll:{type:Boolean,default:!1},label:{type:String,default:"Agence"},showLabel:{type:Boolean,default:!0},disabled:{type:Boolean,default:!1}},data(){return{branches:[],loading:!1,selected:this.modelValue||(this.isMulti?[]:"")}},watch:{modelValue(e){this.selected=e}},methods:{async loadBranches(){this.loading=!0;try{const e=await window.melodi.api.get("/api/base/branches?per_page=100");e&&e.data&&e.data.data&&(this.branches=e.data.data.items||e.data.data)}catch(e){console.warn("Erreur chargement branches",e)}finally{this.loading=!1}},onChange(){this.$emit("update:modelValue",this.selected),this.$emit("change",this.selected)}},mounted(){this.loadBranches()},template:`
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
        <option v-else value="">-- S\xE9lectionner une agence --</option>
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
  `};export{a as MelodiBranchSelect};
//# sourceMappingURL=melodi-branch-select.js.map
