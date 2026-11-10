import { MelodiStore } from '/static/base/melodiJS/index.js';
import type { StoreContext } from '/static/base/melodiJS/store.js';
import type {
  MediaItem,
  StorageService,
  MediaFilters,
  MediaPaginationPayload,
  MediaState,
  MediaUpdatePayload
} from './types.js';

export const store = new MelodiStore({
  state: {
    mediaList: [] as MediaItem[],
    total: 0,
    page: 1,
    perPage: 24,
    totalPages: 1,
    storageServices: [] as StorageService[],
    activeStorageServices: [] as StorageService[],
    filters: {
      search: '',
      type: '',
      storage: '',
      sort: 'created_desc',
    } as MediaFilters,
    viewMode: 'grid' as 'grid' | 'list',
    selectedMedia: null as MediaItem | null,
    loading: false,
    uploading: false,
    uploadProgress: 0,
    error: null as string | null,
    successMessage: null as string | null,
  } as MediaState,

  mutations: {
    SET_MEDIA(state: MediaState, payload: MediaPaginationPayload | MediaItem[]) {
      const normalize = (item: any) => ({
        ...item,
        id: item.id || item.media_id,
        media_id: item.media_id || item.id,
      });
      if (Array.isArray(payload)) {
        state.mediaList = payload.map(normalize);
      } else if (payload && typeof payload === 'object') {
        const raw = payload.items || payload.data || [];
        state.mediaList = Array.isArray(raw) ? raw.map(normalize) : [];
        state.total = payload.total !== undefined ? payload.total : state.mediaList.length;
        state.page = payload.page || state.page;
        state.perPage = payload.per_page || state.perPage;
        state.totalPages = payload.total_pages || Math.ceil((state.total || 1) / state.perPage);
      }
    },
    SET_PAGE(state: MediaState, page: number) {
      state.page = page;
    },
    SET_FILTERS(state: MediaState, filters: Partial<MediaFilters>) {
      state.filters = { ...state.filters, ...filters };
    },
    SET_VIEW_MODE(state: MediaState, mode: 'grid' | 'list') {
      state.viewMode = mode;
      try {
        localStorage.setItem('melodi_media_view_mode', mode);
      } catch {
        // localStorage not available
      }
    },
    SET_STORAGE_SERVICES(state: MediaState, services: StorageService[]) {
      state.storageServices = services || [];
      state.activeStorageServices = (services || []).filter((s) => s.is_active);
    },
    SET_SELECTED_MEDIA(state: MediaState, media: MediaItem | null) {
      state.selectedMedia = media;
    },
    SET_LOADING(state: MediaState, loading: boolean) {
      state.loading = loading;
    },
    SET_UPLOADING(state: MediaState, uploading: boolean) {
      state.uploading = uploading;
    },
    SET_UPLOAD_PROGRESS(state: MediaState, progress: number) {
      state.uploadProgress = progress;
    },
    SET_ERROR(state: MediaState, error: string | null) {
      state.error = error;
    },
    SET_SUCCESS_MESSAGE(state: MediaState, msg: string | null) {
      state.successMessage = msg;
    },
  },

  actions: {
    async fetchMedia({ state, commit }: StoreContext, page = 1) {
      commit('SET_LOADING', true);
      commit('SET_ERROR', null);
      try {
        const params = new URLSearchParams({
          page: String(page),
          per_page: String(state.perPage),
        });
        if (state.filters.search) params.append('q', state.filters.search);
        if (state.filters.type) params.append('type', state.filters.type);
        if (state.filters.storage) params.append('storage', state.filters.storage);
        if (state.filters.sort) params.append('sort', state.filters.sort);

        const res = await (window as any).melodi.api.get(`/api/base/media?${params.toString()}`);
        if (res && res.success) {
          commit('SET_MEDIA', res.data || res);
        } else {
          commit('SET_ERROR', res?.error || 'Erreur lors du chargement des médias');
        }
      } catch (err: any) {
        commit('SET_ERROR', err.message || 'Erreur réseau');
      } finally {
        commit('SET_LOADING', false);
      }
    },

    async fetchStorageServices({ commit }: StoreContext) {
      try {
        const res = await (window as any).melodi.api.get('/api/base/media/storage-services');
        if (res && res.success) {
          commit('SET_STORAGE_SERVICES', res.data || []);
        }
      } catch {
        // ignore storage fetch failure
      }
    },

    async uploadFiles(
      { dispatch, commit }: StoreContext,
      { files, storageBackend }: { files: File[]; storageBackend?: string }
    ) {
      if (!files || files.length === 0) return { success: false, error: 'Aucun fichier sélectionné' };

      commit('SET_UPLOADING', true);
      commit('SET_UPLOAD_PROGRESS', 10);
      commit('SET_ERROR', null);

      try {
        const formData = new FormData();
        for (const fileItem of files) {
          const raw = (fileItem as any).raw || fileItem;
          const fileName = raw.name || 'file';
          formData.append('files', raw, fileName);
          formData.append('file', raw, fileName);
        }
        if (storageBackend) {
          formData.append('storage_backend', storageBackend);
        }

        commit('SET_UPLOAD_PROGRESS', 40);

        const response = await fetch('/api/base/media/upload', {
          method: 'POST',
          body: formData,
        });

        commit('SET_UPLOAD_PROGRESS', 80);

        const data = await response.json();
        if (response.ok && data.success) {
          commit('SET_UPLOAD_PROGRESS', 100);
          commit(
            'SET_SUCCESS_MESSAGE',
            files.length > 1
              ? `${files.length} fichiers téléversés avec succès !`
              : 'Fichier téléversé avec succès !'
          );
          setTimeout(() => commit('SET_SUCCESS_MESSAGE', null), 4000);
          await dispatch('fetchMedia', 1);
          return { success: true, data: data.data };
        } else {
          const err = data.error || 'Erreur lors du téléversement';
          commit('SET_ERROR', err);
          return { success: false, error: err };
        }
      } catch (err: any) {
        const msg = err.message || 'Erreur réseau durant le téléversement';
        commit('SET_ERROR', msg);
        return { success: false, error: msg };
      } finally {
        commit('SET_UPLOADING', false);
        commit('SET_UPLOAD_PROGRESS', 0);
      }
    },

    async updateMetadata(
      { dispatch, commit }: StoreContext,
      { mediaId, metadata }: { mediaId: string; metadata: MediaUpdatePayload }
    ) {
      if (!mediaId) return { success: false, error: 'ID de média manquant' };
      commit('SET_ERROR', null);
      try {
        const res = await (window as any).melodi.api.post(`/api/base/media/${mediaId}/update`, {
          media_id: mediaId,
          ...metadata,
        });
        if (res && res.success) {
          commit('SET_SUCCESS_MESSAGE', 'Métadonnées mises à jour avec succès');
          setTimeout(() => commit('SET_SUCCESS_MESSAGE', null), 3000);
          await dispatch('fetchMedia', 1);
          return { success: true };
        } else {
          commit('SET_ERROR', res?.error || 'Erreur mise à jour métadonnées');
          return { success: false, error: res?.error };
        }
      } catch (err: any) {
        commit('SET_ERROR', err.message || 'Erreur réseau');
        return { success: false, error: err.message };
      }
    },

    async deleteMedia({ dispatch, commit }: StoreContext, mediaId: string) {
      if (!mediaId) return { success: false, error: 'ID de média manquant' };
      if (!confirm('Confirmez-vous la suppression de ce média ? Cette action est irréversible.')) {
        return { success: false };
      }

      commit('SET_ERROR', null);
      try {
        const res = await (window as any).melodi.api.post(`/api/base/media/${mediaId}/delete`, {
          media_id: mediaId,
        });
        if (res && res.success) {
          commit('SET_SUCCESS_MESSAGE', 'Média supprimé avec succès');
          setTimeout(() => commit('SET_SUCCESS_MESSAGE', null), 3000);
          await dispatch('fetchMedia', 1);
          return { success: true };
        } else {
          commit('SET_ERROR', res?.error || 'Erreur lors de la suppression');
          return { success: false, error: res?.error };
        }
      } catch (err: any) {
        commit('SET_ERROR', err.message || 'Erreur réseau');
        return { success: false, error: err.message };
      }
    },
  },
});
