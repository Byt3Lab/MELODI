export interface MediaItem {
  id: string;
  media_id?: string;
  filename: string;
  title?: string;
  alt_text?: string;
  caption?: string;
  description?: string;
  mime_type: string;
  media_type: 'image' | 'video' | 'audio' | 'document' | 'archive' | 'file';
  file_size: number;
  width?: number | null;
  height?: number | null;
  url: string;
  storage_backend: string;
  created_at: string;
  updated_at?: string;
}

export interface StorageService {
  id: string;
  name: string;
  type: string;
  is_active: boolean;
  is_default: boolean;
  config?: Record<string, unknown>;
}

export interface MediaFilters {
  search: string;
  type: string;
  storage: string;
  sort: string;
}

export interface MediaPaginationPayload {
  items?: MediaItem[];
  data?: MediaItem[];
  total?: number;
  page?: number;
  per_page?: number;
  total_pages?: number;
}

export interface MediaState {
  mediaList: MediaItem[];
  total: number;
  page: number;
  perPage: number;
  totalPages: number;
  storageServices: StorageService[];
  activeStorageServices: StorageService[];
  filters: MediaFilters;
  viewMode: 'grid' | 'list';
  selectedMedia: MediaItem | null;
  loading: boolean;
  uploading: boolean;
  uploadProgress: number;
  error: string | null;
  successMessage: string | null;
}

export interface MediaUpdatePayload {
  title?: string;
  alt_text?: string;
  caption?: string;
  description?: string;
}
