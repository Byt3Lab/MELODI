const d={name:"MelodiMediaPicker",delimiters:["[[","]]"],props:{modelValue:{type:[String,Array],default:""},isMulti:{type:Boolean,default:!1},label:{type:String,default:"M\xE9dia(s)"},accept:{type:String,default:"image/*"},maxItems:{type:Number,default:6},disabled:{type:Boolean,default:!1}},data(){return{selectedMedia:this.isMulti?Array.isArray(this.modelValue)?[...this.modelValue]:[]:this.modelValue||"",showModal:!1,mediaList:[],loading:!1,uploading:!1}},watch:{modelValue(e){this.selectedMedia=this.isMulti?Array.isArray(e)?[...e]:[]:e||""}},methods:{async fetchMedia(){this.loading=!0;try{const e=await window.melodi.api.get("/api/base/media?per_page=50");e&&e.data&&e.data.data&&(this.mediaList=e.data.data.items||e.data.data)}catch(e){console.warn("Erreur chargement media",e)}finally{this.loading=!1}},openPicker(){this.disabled||(this.showModal=!0,this.fetchMedia())},closePicker(){this.showModal=!1},selectMedia(e){this.isMulti?this.selectedMedia.includes(e.id)?this.removeMedia(e.id):this.selectedMedia.length<this.maxItems&&(this.selectedMedia.push(e.id),this.emitUpdate()):(this.selectedMedia=e.id,this.emitUpdate(),this.closePicker())},removeMedia(e){this.isMulti?this.selectedMedia=this.selectedMedia.filter(t=>t!==e):this.selectedMedia="",this.emitUpdate()},emitUpdate(){this.$emit("update:modelValue",this.selectedMedia),this.$emit("change",this.selectedMedia)},isSelected(e){return this.isMulti?this.selectedMedia.includes(e):this.selectedMedia===e},async onFileUpload(e){const t=e.target.files&&e.target.files[0];if(!t)return;this.uploading=!0;const s=new FormData;s.append("file",t);try{const i=await window.melodi.api.post("/api/base/media/upload",s,{headers:{"Content-Type":"multipart/form-data"}});if(i&&i.data&&i.data.data){const a=i.data.data;this.mediaList.unshift(a),this.selectMedia(a)}}catch(i){console.error("Erreur upload m\xE9dia",i)}finally{this.uploading=!1,e.target.value=""}}},template:`
    <div class="melodi-media-picker">
      <label v-if="label" class="form-label small text-muted mb-1">[[ label ]]</label>
      
      <!-- Affichage s\xE9lectionn\xE9 -->
      <div class="d-flex flex-wrap gap-2 align-items-center mb-2">
        <template v-if="isMulti">
          <div v-for="id in selectedMedia" :key="id" class="position-relative border rounded p-1 ds-card" style="width: 72px; height: 72px;">
            <img :src="'/api/base/media/' + id + '/preview'" class="w-100 h-100 object-fit-cover rounded" />
            <button type="button" class="btn btn-sm btn-danger position-absolute top-0 end-0 p-0 rounded-circle" style="width: 18px; height: 18px; line-height: 14px; font-size: 11px;" @click="removeMedia(id)">&times;</button>
          </div>
        </template>
        <template v-else-if="selectedMedia">
          <div class="position-relative border rounded p-1 ds-card" style="width: 80px; height: 80px;">
            <img :src="'/api/base/media/' + selectedMedia + '/preview'" class="w-100 h-100 object-fit-cover rounded" />
            <button type="button" class="btn btn-sm btn-danger position-absolute top-0 end-0 p-0 rounded-circle" style="width: 18px; height: 18px; line-height: 14px; font-size: 11px;" @click="removeMedia(selectedMedia)">&times;</button>
          </div>
        </template>

        <button 
          type="button" 
          class="btn btn-outline-secondary ds-btn btn-sm d-flex flex-column align-items-center justify-content-center p-2"
          style="min-width: 80px; min-height: 72px; border-style: dashed;"
          @click="openPicker"
          :disabled="disabled || (isMulti && selectedMedia.length >= maxItems)"
        >
          <i class="bi bi-images mb-1"></i>
          <span style="font-size: 11px;">Choisir</span>
        </button>
      </div>

      <!-- Modal Modal-Picker -->
      <div v-if="showModal" class="modal fade show d-block" tabindex="-1" style="background: rgba(0,0,0,0.5); z-index: 1060;">
        <div class="modal-dialog modal-lg modal-dialog-scrollable">
          <div class="modal-content ds-card">
            <div class="modal-header py-2">
              <h6 class="modal-title m-0">S\xE9lectionner un m\xE9dia</h6>
              <button type="button" class="btn-close" @click="closePicker"></button>
            </div>
            <div class="modal-body">
              <div class="d-flex justify-content-between align-items-center mb-3">
                <input type="file" :accept="accept" class="form-control form-control-sm w-auto" @change="onFileUpload" :disabled="uploading" />
                <span v-if="uploading" class="spinner-border spinner-border-sm text-primary"></span>
              </div>
              <div v-if="loading" class="text-center py-4">
                <div class="spinner-border text-primary" role="status"></div>
              </div>
              <div v-else-if="mediaList.length === 0" class="text-center py-4 text-muted">
                Aucun m\xE9dia disponible. T\xE9l\xE9versez un fichier ci-dessus.
              </div>
              <div v-else class="row g-2">
                <div v-for="m in mediaList" :key="m.id" class="col-3 col-sm-2">
                  <div 
                    class="border rounded p-1 position-relative cursor-pointer"
                    :class="{ 'border-primary border-2 shadow-sm': isSelected(m.id) }"
                    style="cursor: pointer; height: 90px;"
                    @click="selectMedia(m)"
                  >
                    <img :src="'/api/base/media/' + m.id + '/preview'" class="w-100 h-100 object-fit-cover rounded" />
                    <span v-if="isSelected(m.id)" class="badge bg-primary position-absolute top-0 end-0 m-1">\u2713</span>
                  </div>
                  <div class="small text-truncate mt-1 text-center" style="font-size: 10px;">[[ m.filename || m.name ]]</div>
                </div>
              </div>
            </div>
            <div class="modal-footer py-2">
              <button type="button" class="btn btn-sm btn-secondary ds-btn" @click="closePicker">Fermer</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  `};export{d as MelodiMediaPicker};
//# sourceMappingURL=melodi-media-picker.js.map
