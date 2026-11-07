import type { ComponentDef } from '/static/base/melodiJS/melodijs.js';
import type { MediaItem, MediaUpdatePayload } from '../types.js';

export const MediaLibraryView: ComponentDef = {
  delimiters: ['[[', ']]'] as [string, string],
  data() {
    return {
      searchQuery: '',
      filterType: '',
      filterStorage: '',
      filterSort: 'created_desc',
      showUploadPanel: false,
      selectedFiles: [] as File[],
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

    toggleUploadPanel(this: any) {
      this.showUploadPanel = !this.showUploadPanel;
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
      const target = e.target as HTMLInputElement;
      const files = Array.from(target.files || []);
      if (files.length > 0) {
        this.selectedFiles = files;
        this.submitUpload();
      }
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
        this.selectedFiles = files;
        this.submitUpload();
      }
    },

    async submitUpload(this: any) {
      if (!this.selectedFiles || this.selectedFiles.length === 0) return;
      const res = await this.$store.dispatch('uploadFiles', {
        files: this.selectedFiles,
        storageBackend: this.targetStorage || undefined,
      });
      if (res && res.success) {
        this.selectedFiles = [];
        this.showUploadPanel = false;
        if (this.$refs && this.$refs.fileInput) {
          (this.$refs.fileInput as HTMLInputElement).value = '';
        }
      }
    },

    openInspector(this: any, m: MediaItem) {
      this.inspectorData = {
        media_id: m.id,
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

    async deleteCurrentMedia(this: any, m: MediaItem) {
      const res = await this.$store.dispatch('deleteMedia', m.id);
      if (res && res.success && this.showInspectorModal && this.inspectorData.media_id === m.id) {
        this.closeInspector();
      }
    },

    copyMediaUrl(this: any, m: MediaItem) {
      const fullUrl = m.url.startsWith('http') ? m.url : window.location.origin + m.url;
      navigator.clipboard.writeText(fullUrl).then(() => {
        this.copiedUrlId = m.id;
        setTimeout(() => {
          if (this.copiedUrlId === m.id) this.copiedUrlId = null;
        }, 1800);
      }).catch(() => {
        alert('URL copiée : ' + fullUrl);
      });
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
