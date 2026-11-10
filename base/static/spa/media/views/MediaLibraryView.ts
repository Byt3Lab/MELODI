import type { ComponentDef } from '/static/base/melodiJS/melodijs.js';
import type { MediaItem, MediaUpdatePayload } from '../types.js';

export interface SelectedFileInfo {
  id: string;
  name: string;
  size: number;
  type: string;
}

export const MediaLibraryView: ComponentDef = {
  delimiters: ['[[', ']]'] as [string, string],
  data() {
    return {
      searchQuery: '',
      filterType: '',
      filterStorage: '',
      filterSort: 'created_desc',
      showUploadModal: false,
      showUploadPanel: false,
      selectedFiles: [] as SelectedFileInfo[],
      targetStorage: '',
      isDragging: false,
      showInspectorModal: false,
      inspectorData: {
        media_id: '',
        title: '',
        alt_text: '',
        caption: '',
        description: '',
        filename: '',
        mime_type: '',
        media_type: 'file',
        file_size: 0,
        width: null as number | null,
        height: null as number | null,
        url: '',
        storage_backend: '',
        created_at: '',
      },
      savingMetadata: false,
      copiedUrlId: null as string | null,
    };
  },

  computed: {
    mediaList(this: any): MediaItem[] {
      return this.$store.state.mediaList || [];
    },
    total(this: any): number {
      return this.$store.state.total || 0;
    },
    page(this: any): number {
      return this.$store.state.page || 1;
    },
    totalPages(this: any): number {
      return this.$store.state.totalPages || 1;
    },
    viewMode(this: any): 'grid' | 'list' {
      return this.$store.state.viewMode || 'grid';
    },
    loading(this: any): boolean {
      return this.$store.state.loading;
    },
    uploading(this: any): boolean {
      return this.$store.state.uploading;
    },
    uploadProgress(this: any): number {
      return this.$store.state.uploadProgress;
    },
    activeStorageServices(this: any) {
      return this.$store.state.activeStorageServices || [];
    },
    storageServices(this: any) {
      return this.$store.state.storageServices || [];
    },
    error(this: any): string | null {
      return this.$store.state.error;
    },
    successMessage(this: any): string | null {
      return this.$store.state.successMessage;
    },
  },

  methods: {
    formatBytes(bytes: number): string {
      if (!bytes || bytes === 0) return '0 o';
      const k = 1024;
      const sizes = ['o', 'Ko', 'Mo', 'Go', 'To'];
      const i = Math.floor(Math.log(bytes) / Math.log(k));
      return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
    },

    getMediaIcon(mimeType: string, mediaType: string): string {
      if (mediaType === 'image') return '/static_base_icons?name=image&fill=%234f46e5';
      if (mediaType === 'video') return '/static_base_icons?name=movie&fill=%23e11d48';
      if (mediaType === 'audio') return '/static_base_icons?name=audiotrack&fill=%23059669';
      if (mediaType === 'document') return '/static_base_icons?name=description&fill=%232563eb';
      if (mediaType === 'archive') return '/static_base_icons?name=folder_zip&fill=%23d97706';
      return '/static_base_icons?name=insert_drive_file&fill=%2364748b';
    },

    setViewMode(this: any, mode: 'grid' | 'list') {
      this.$store.commit('SET_VIEW_MODE', mode);
    },

    clearSelectedFiles(this: any) {
      this._rawFiles = [];
      this.selectedFiles = [];
    },

    openUploadModal(this: any) {
      this.clearSelectedFiles();
      this.showUploadModal = true;
    },

    closeUploadModal(this: any) {
      if (this.uploading) return;
      this.clearSelectedFiles();
      this.showUploadModal = false;
    },

    toggleUploadPanel(this: any) {
      this.openUploadModal();
    },

    triggerFileInput(this: any) {
      const input = (document.getElementById('media-modal-file-input') || (this.$refs && this.$refs.fileInputModal)) as HTMLInputElement | null;
      if (input) {
        input.click();
      }
    },

    addFiles(this: any, files: File[]) {
      if (!this._rawFiles) {
        this._rawFiles = [];
      }
      for (const file of files) {
        try {
          (file as any).__melodi_raw = true;
        } catch {
          // ignore
        }
        const exists = this._rawFiles.some((f: File) => f.name === file.name && f.size === file.size);
        if (!exists) {
          this._rawFiles.push(file);
        }
      }
      this.selectedFiles = this._rawFiles.map((f: File, idx: number) => ({
        id: `${f.name}_${f.size}_${idx}`,
        name: f.name,
        size: f.size,
        type: f.type,
      }));
    },

    onFilesSelected(this: any, e: Event) {
      const target = e.target as HTMLInputElement;
      const fileList = target.files;
      if (fileList && fileList.length > 0) {
        this.addFiles(Array.from(fileList));
      }
      target.value = '';
    },

    removeSelectedFile(this: any, index: number) {
      if (this._rawFiles && index >= 0 && index < this._rawFiles.length) {
        this._rawFiles.splice(index, 1);
        this.selectedFiles = this._rawFiles.map((f: File, idx: number) => ({
          id: `${f.name}_${f.size}_${idx}`,
          name: f.name,
          size: f.size,
          type: f.type,
        }));
      }
    },

    onFilterChange(this: any) {
      this.$store.commit('SET_FILTERS', {
        search: this.searchQuery,
        type: this.filterType,
        storage: this.filterStorage,
        sort: this.filterSort,
      });
      this.$store.dispatch('fetchMedia', 1);
    },

    goToPage(this: any, p: number) {
      if (p < 1 || p > this.totalPages || p === this.page) return;
      this.$store.dispatch('fetchMedia', p);
    },

    onFileSelected(this: any, e: Event) {
      this.onFilesSelected(e);
    },

    onDragOver(this: any, e: DragEvent) {
      e.preventDefault();
      this.isDragging = true;
    },

    onDragLeave(this: any) {
      this.isDragging = false;
    },

    onDrop(this: any, e: DragEvent) {
      e.preventDefault();
      this.isDragging = false;
      const files = Array.from(e.dataTransfer?.files || []);
      if (files.length > 0) {
        this.addFiles(files);
      }
    },

    async submitUpload(this: any) {
      const rawList = this._rawFiles && this._rawFiles.length > 0 ? [...this._rawFiles] : [];
      if (rawList.length === 0) return;
      const res = await this.$store.dispatch('uploadFiles', {
        files: rawList,
        storageBackend: this.targetStorage || undefined,
      });
      if (res && res.success) {
        this.clearSelectedFiles();
        this.showUploadModal = false;
        this.showUploadPanel = false;
      }
    },

    openInspector(this: any, m: any) {
      if (!m) return;
      const mediaId = m.media_id || m.id || '';
      this.inspectorData = {
        media_id: mediaId,
        title: m.title || '',
        alt_text: m.alt_text || '',
        caption: m.caption || '',
        description: m.description || '',
        filename: m.filename || '',
        mime_type: m.mime_type || '',
        media_type: m.media_type || 'file',
        file_size: m.file_size || 0,
        width: m.width || null,
        height: m.height || null,
        url: m.url || '',
        storage_backend: m.storage_backend || '',
        created_at: m.created_at || '',
      };
      this.showInspectorModal = true;
    },

    closeInspector(this: any) {
      this.showInspectorModal = false;
    },

    async saveInspectorMetadata(this: any) {
      if (!this.inspectorData.media_id) return;
      this.savingMetadata = true;
      const payload: MediaUpdatePayload = {
        title: this.inspectorData.title,
        alt_text: this.inspectorData.alt_text,
        caption: this.inspectorData.caption,
        description: this.inspectorData.description,
      };
      const res = await this.$store.dispatch('updateMetadata', {
        mediaId: this.inspectorData.media_id,
        metadata: payload,
      });
      this.savingMetadata = false;
      if (res && res.success) {
        this.closeInspector();
      }
    },

    async deleteCurrentMedia(this: any, m?: any) {
      const mediaId = (m && typeof m === 'object' && !(m instanceof Event) && (m.media_id || m.id))
        || this.inspectorData.media_id;
      if (!mediaId) return;
      const res = await this.$store.dispatch('deleteMedia', mediaId);
      if (res && res.success && this.showInspectorModal) {
        this.closeInspector();
      }
    },

    copyLink(this: any, url: string, mediaId?: string) {
      const targetUrl = url || this.inspectorData.url;
      if (!targetUrl) return;
      const fullUrl = targetUrl.startsWith('http') ? targetUrl : window.location.origin + targetUrl;
      const idToTrack = mediaId || this.inspectorData.media_id;
      navigator.clipboard.writeText(fullUrl).then(() => {
        this.copiedUrlId = idToTrack;
        setTimeout(() => {
          if (this.copiedUrlId === idToTrack) this.copiedUrlId = null;
        }, 1800);
      }).catch(() => {
        alert('URL copiée : ' + fullUrl);
      });
    },

    copyMediaUrl(this: any, m: any) {
      const mediaId = (m && (m.media_id || m.id)) || this.inspectorData.media_id;
      const url = (m && m.url) || this.inspectorData.url;
      this.copyLink(url, mediaId);
    },
  },

  mounted(this: any) {
    try {
      const savedMode = localStorage.getItem('melodi_media_view_mode');
      if (savedMode === 'list' || savedMode === 'grid') {
        this.$store.commit('SET_VIEW_MODE', savedMode);
      }
    } catch {
      // ignore
    }

    this.$store.dispatch('fetchStorageServices');
    this.$store.dispatch('fetchMedia', 1);
  },

  template: { el: '#tpl-media-library' },
};
