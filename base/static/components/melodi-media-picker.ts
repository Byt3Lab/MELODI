// @ts-nocheck
/**
 * Composant Réutilisable MelodiJS : Sélecteur de Médias / Galerie
 * Conforme aux standards AGENTS.md §8.5 & §8.6.
 */
export const MelodiMediaPicker = {
  name: 'MelodiMediaPicker',
  delimiters: ['[[', ']]'],
  props: {
    modelValue: { type: [String, Array], default: '' },
    isMulti: { type: Boolean, default: false },
    label: { type: String, default: 'Média(s)' },
    accept: { type: String, default: 'image/*' },
    maxItems: { type: Number, default: 6 },
    disabled: { type: Boolean, default: false },
  },
  data() {
    return {
      selectedMedia: this.isMulti ? (Array.isArray(this.modelValue) ? [...this.modelValue] : []) : (this.modelValue || ''),
      showModal: false,
      mediaList: [],
      loading: false,
      uploading: false,
    };
  },
  watch: {
    modelValue(val) {
      this.selectedMedia = this.isMulti ? (Array.isArray(val) ? [...val] : []) : (val || '');
    },
  },
  methods: {
    async fetchMedia() {
      this.loading = true;
      try {
        const res = await window.melodi.api.get('/api/base/media?per_page=50');
        if (res && res.data && res.data.data) {
          this.mediaList = res.data.data.items || res.data.data;
        }
      } catch (e) {
        console.warn('Erreur chargement media', e);
      } finally {
        this.loading = false;
      }
    },
    openPicker() {
      if (this.disabled) return;
      this.showModal = true;
      this.fetchMedia();
    },
    closePicker() {
      this.showModal = false;
    },
    selectMedia(item) {
      if (this.isMulti) {
        if (!this.selectedMedia.includes(item.id)) {
          if (this.selectedMedia.length < this.maxItems) {
            this.selectedMedia.push(item.id);
            this.emitUpdate();
          }
        } else {
          this.removeMedia(item.id);
        }
      } else {
        this.selectedMedia = item.id;
        this.emitUpdate();
        this.closePicker();
      }
    },
    removeMedia(id) {
      if (this.isMulti) {
        this.selectedMedia = this.selectedMedia.filter(m => m !== id);
      } else {
        this.selectedMedia = '';
      }
      this.emitUpdate();
    },
    emitUpdate() {
      this.$emit('update:modelValue', this.selectedMedia);
      this.$emit('change', this.selectedMedia);
    },
    isSelected(id) {
      return this.isMulti ? this.selectedMedia.includes(id) : this.selectedMedia === id;
    },
    async onFileUpload(event) {
      const file = event.target.files && event.target.files[0];
      if (!file) return;
      this.uploading = true;
      const formData = new FormData();
      formData.append('file', file);
      try {
        const res = await window.melodi.api.post('/api/base/media/upload', formData, {
          headers: { 'Content-Type': 'multipart/form-data' }
        });
        if (res && res.data && res.data.data) {
          const newMedia = res.data.data;
          this.mediaList.unshift(newMedia);
          this.selectMedia(newMedia);
        }
      } catch (e) {
        console.error('Erreur upload média', e);
      } finally {
        this.uploading = false;
        event.target.value = '';
      }
    }
  },
  template: `
    <div class="melodi-media-picker">
      <label v-if="label" class="form-label small text-muted mb-1">[[ label ]]</label>
      
      <!-- Affichage sélectionné -->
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
              <h6 class="modal-title m-0">Sélectionner un média</h6>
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
                Aucun média disponible. Téléversez un fichier ci-dessus.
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
                    <span v-if="isSelected(m.id)" class="badge bg-primary position-absolute top-0 end-0 m-1">✓</span>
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
  `
};
