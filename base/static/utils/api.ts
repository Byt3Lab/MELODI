/**
 * MELODI ERP — Universal Frontend API Client, Cache Engine & Skeleton Toolkit
 * TypeScript Source
 * 
 * Provides:
 * 1. window.melodi.api (Universal fetch client, REST helpers, deduplication, auto-headers, toasts)
 * 2. window.melodi.cache (Configurable cache with Memory/Session/Local storage, SWR, TTL, Tag invalidation)
 * 3. window.melodi.skeleton (Pre-composed skeletons generator and loading state wrapper)
 */

export interface MelodiAPIErrorOptions {
    status?: number;
    code?: string;
    details?: any;
    response?: Response | null;
    data?: any;
}

export interface CacheEntry<T = any> {
    data: T;
    createdAt: number;
    expiresAt: number | null;
    tags: string[];
}

export type CacheStorageDriver = 'memory' | 'session' | 'local' | string;

export interface CacheAdapter {
    get(key: string): Promise<any> | any;
    set(key: string, value: any): Promise<void> | void;
    delete(key: string): Promise<void> | void;
    clear(): Promise<void> | void;
}

export interface CacheSetOptions {
    ttl?: number;
    storage?: CacheStorageDriver;
    tags?: string[];
}

export interface CacheOptions extends CacheSetOptions {
    strategy?: 'cache-first' | 'stale-while-revalidate' | 'network-first';
    onUpdate?: (freshData: any) => void;
}

export interface CacheStatsData {
    hits: number;
    misses: number;
    writes: number;
}

export interface CacheStats extends CacheStatsData {
    memoryEntries: number;
    hitRate: string;
}

export interface MelodiAPIConfig {
    baseURL?: string;
    defaultTimeout?: number;
    cache?: any; // MelodiCache instance
}

export interface RequestOptions extends RequestInit {
    params?: Record<string, any>;
    cache?: boolean | CacheOptions | any;
    cacheKey?: string;
    timeout?: number;
    notifyOnError?: boolean;
    notifyOnSuccess?: boolean | string;
    invalidateTags?: string[];
    body?: any;
    headers?: Record<string, string> | any;
}

export type RequestInterceptor = (config: RequestOptions) => Promise<RequestOptions | void> | RequestOptions | void;
export type ResponseInterceptor = (data: any, response: Response) => Promise<any> | any;

export interface TableSkeletonOptions {
    rows?: number;
    cols?: number;
    className?: string;
}

export interface CardSkeletonOptions {
    className?: string;
    withImage?: boolean;
}

export interface ListSkeletonOptions {
    items?: number;
    className?: string;
}

export interface FormSkeletonOptions {
    fields?: number;
    className?: string;
}

export interface StatSkeletonOptions {
    className?: string;
}

export interface SkeletonWrapOptions {
    preset?: 'table' | 'card' | 'list' | 'form' | 'stat';
    removeSkeletonOnComplete?: boolean;
    [key: string]: any;
}

declare global {
    interface Window {
        MelodiAPIError: any;
        MelodiCache: any;
        MelodiAPI: any;
        MelodiSkeleton: any;
        melodi: {
            api: any;
            cache: any;
            skeleton: any;
            Toast?: {
                notify: (opts: { message: string; variant?: string; title?: string }) => void;
            };
            [key: string]: any;
        };
        mljs: {
            api: any;
            cache: any;
            skeleton: any;
            [key: string]: any;
        };
        showDsToast?: (message: string, variant?: string, title?: string) => void;
    }
}

(function (global: any) {
    'use strict';

    /* ═══════════════════════════════════════════════════════════════════════════
       1. MELODI API ERROR
       ═══════════════════════════════════════════════════════════════════════════ */
    class MelodiAPIError extends Error {
        status: number;
        code: string;
        details: any;
        response: Response | null;
        data: any;

        constructor(message: string, options: MelodiAPIErrorOptions = {}) {
            super(message);
            this.name = 'MelodiAPIError';
            this.status = options.status || 500;
            this.code = options.code || 'API_ERROR';
            this.details = options.details || null;
            this.response = options.response || null;
            this.data = options.data || null;
        }
    }

    /* ═══════════════════════════════════════════════════════════════════════════
       2. MELODI CLIENT CACHE ENGINE
       ═══════════════════════════════════════════════════════════════════════════ */
    class MelodiCache {
        prefix: string;
        memoryStore: Map<string, CacheEntry>;
        customAdapters: Map<string, CacheAdapter>;
        defaultTTL: number;
        statsData: CacheStatsData;

        constructor(options: { prefix?: string; defaultTTL?: number } = {}) {
            this.prefix = options.prefix || 'ml_cache_';
            this.memoryStore = new Map<string, CacheEntry>();
            this.customAdapters = new Map<string, CacheAdapter>();
            this.defaultTTL = options.defaultTTL || 60000; // 1 minute default
            this.statsData = { hits: 0, misses: 0, writes: 0 };
        }

        /**
         * Register a custom storage adapter (e.g. IndexedDB, local store)
         */
        registerAdapter(name: string, adapter: CacheAdapter): void {
            if (!adapter || typeof adapter.get !== 'function' || typeof adapter.set !== 'function') {
                throw new Error(`Invalid cache adapter '${name}': must implement get, set, delete, clear`);
            }
            this.customAdapters.set(name, adapter);
        }

        _getStorage(driver: string): Storage | CacheAdapter | null {
            if (driver === 'session' && typeof window !== 'undefined' && window.sessionStorage) {
                return window.sessionStorage;
            }
            if (driver === 'local' && typeof window !== 'undefined' && window.localStorage) {
                return window.localStorage;
            }
            if (this.customAdapters.has(driver)) {
                return this.customAdapters.get(driver)!;
            }
            return null; // Fallback to memory
        }

        _serializeKey(key: string): string {
            return `${this.prefix}${key}`;
        }

        /**
         * Retrieve an item from the cache
         */
        async get<T = any>(key: string, storageDriver: string = 'memory'): Promise<T | null> {
            const storage = this._getStorage(storageDriver);
            let entry: CacheEntry<T> | null = null;

            if (!storage) {
                entry = (this.memoryStore.get(key) as CacheEntry<T>) || null;
            } else if ('getItem' in storage && typeof storage.getItem === 'function') {
                const raw = storage.getItem(this._serializeKey(key));
                if (raw) {
                    try {
                        entry = JSON.parse(raw);
                    } catch (e) {
                        entry = null;
                    }
                }
            } else if ('get' in storage && typeof (storage as CacheAdapter).get === 'function') {
                entry = await (storage as CacheAdapter).get(key);
            }

            if (!entry) {
                this.statsData.misses++;
                return null;
            }

            // Verify TTL
            const now = Date.now();
            if (entry.expiresAt && now > entry.expiresAt) {
                await this.delete(key, storageDriver);
                this.statsData.misses++;
                return null;
            }

            this.statsData.hits++;
            return entry.data;
        }

        /**
         * Store an item in the cache with options
         */
        async set<T = any>(key: string, data: T, options: CacheSetOptions = {}): Promise<T> {
            const ttl = typeof options.ttl === 'number' ? options.ttl : this.defaultTTL;
            const storageDriver = options.storage || 'memory';
            const tags = Array.isArray(options.tags) ? options.tags : [];
            const now = Date.now();

            const entry: CacheEntry<T> = {
                data: data,
                createdAt: now,
                expiresAt: ttl > 0 ? now + ttl : null,
                tags: tags
            };

            const storage = this._getStorage(storageDriver);

            if (!storage) {
                this.memoryStore.set(key, entry);
            } else if ('setItem' in storage && typeof storage.setItem === 'function') {
                try {
                    storage.setItem(this._serializeKey(key), JSON.stringify(entry));
                } catch (e) {
                    console.warn(`[MelodiCache] Storage quota exceeded for ${storageDriver}:`, e);
                }
            } else if ('set' in storage && typeof (storage as CacheAdapter).set === 'function') {
                await (storage as CacheAdapter).set(key, entry);
            }

            this.statsData.writes++;
            return data;
        }

        /**
         * Delete a specific cache key
         */
        async delete(key: string, storageDriver: string = 'all'): Promise<void> {
            const drivers = storageDriver === 'all'
                ? ['memory', 'session', 'local', ...Array.from(this.customAdapters.keys())]
                : [storageDriver];

            for (const driver of drivers) {
                const storage = this._getStorage(driver);
                if (!storage) {
                    this.memoryStore.delete(key);
                } else if ('removeItem' in storage && typeof storage.removeItem === 'function') {
                    storage.removeItem(this._serializeKey(key));
                } else if ('delete' in storage && typeof (storage as CacheAdapter).delete === 'function') {
                    await (storage as CacheAdapter).delete(key);
                }
            }
        }

        /**
         * Invalidate cache entries by tag
         */
        async invalidateTag(tag: string): Promise<void> {
            if (!tag) return;

            // 1. Memory store
            this.memoryStore.forEach((entry, key) => {
                if (entry && Array.isArray(entry.tags) && entry.tags.includes(tag)) {
                    this.memoryStore.delete(key);
                }
            });

            // 2. Web Storages (sessionStorage & localStorage)
            const webStorages: Storage[] = [];
            if (typeof window !== 'undefined') {
                if (window.sessionStorage) webStorages.push(window.sessionStorage);
                if (window.localStorage) webStorages.push(window.localStorage);
            }

            for (const store of webStorages) {
                const keysToRemove: string[] = [];
                for (let i = 0; i < store.length; i++) {
                    const fullKey = store.key(i);
                    if (fullKey && fullKey.startsWith(this.prefix)) {
                        try {
                            const raw = store.getItem(fullKey);
                            const entry = raw ? JSON.parse(raw) : null;
                            if (entry && Array.isArray(entry.tags) && entry.tags.includes(tag)) {
                                keysToRemove.push(fullKey);
                            }
                        } catch (e) {}
                    }
                }
                keysToRemove.forEach(k => store.removeItem(k));
            }
        }

        /**
         * Invalidate cache entries by URL pattern (wildcard, e.g. /api/orders*)
         */
        async invalidatePattern(pattern: string): Promise<void> {
            if (!pattern) return;
            const regex = new RegExp('^' + pattern.replace(/\*/g, '.*') + '$');

            // 1. Memory store
            for (const key of Array.from(this.memoryStore.keys())) {
                if (regex.test(key)) {
                    this.memoryStore.delete(key);
                }
            }

            // 2. Web Storages
            const webStorages: Storage[] = [];
            if (typeof window !== 'undefined') {
                if (window.sessionStorage) webStorages.push(window.sessionStorage);
                if (window.localStorage) webStorages.push(window.localStorage);
            }

            for (const store of webStorages) {
                const keysToRemove: string[] = [];
                for (let i = 0; i < store.length; i++) {
                    const fullKey = store.key(i);
                    if (fullKey && fullKey.startsWith(this.prefix)) {
                        const rawKey = fullKey.substring(this.prefix.length);
                        if (regex.test(rawKey)) {
                            keysToRemove.push(fullKey);
                        }
                    }
                }
                keysToRemove.forEach(k => store.removeItem(k));
            }
        }

        /**
         * Clear all cached data
         */
        async clear(storageDriver: string = 'all'): Promise<void> {
            if (storageDriver === 'all' || storageDriver === 'memory') {
                this.memoryStore.clear();
            }

            if (typeof window !== 'undefined') {
                if ((storageDriver === 'all' || storageDriver === 'session') && window.sessionStorage) {
                    this._clearWebStorage(window.sessionStorage);
                }
                if ((storageDriver === 'all' || storageDriver === 'local') && window.localStorage) {
                    this._clearWebStorage(window.localStorage);
                }
            }

            for (const name of Array.from(this.customAdapters.keys())) {
                const adapter = this.customAdapters.get(name)!;
                if ((storageDriver === 'all' || storageDriver === name) && typeof adapter.clear === 'function') {
                    await adapter.clear();
                }
            }
        }

        _clearWebStorage(store: Storage): void {
            const keysToRemove: string[] = [];
            for (let i = 0; i < store.length; i++) {
                const k = store.key(i);
                if (k && k.startsWith(this.prefix)) {
                    keysToRemove.push(k);
                }
            }
            keysToRemove.forEach(k => store.removeItem(k));
        }

        /**
         * Return cache usage statistics
         */
        stats(): CacheStats {
            const total = this.statsData.hits + this.statsData.misses;
            return {
                ...this.statsData,
                memoryEntries: this.memoryStore.size,
                hitRate: total > 0 ? ((this.statsData.hits / total) * 100).toFixed(1) + '%' : '0%'
            };
        }
    }

    /* ═══════════════════════════════════════════════════════════════════════════
       3. MELODI UNIVERSAL API CLIENT
       ═══════════════════════════════════════════════════════════════════════════ */
    class MelodiAPI {
        baseURL: string;
        defaultTimeout: number;
        cache: MelodiCache;
        inFlightRequests: Map<string, Promise<any>>;
        interceptors: {
            request: RequestInterceptor[];
            response: ResponseInterceptor[];
        };

        constructor(config: MelodiAPIConfig = {}) {
            this.baseURL = config.baseURL || '';
            this.defaultTimeout = config.defaultTimeout || 30000;
            this.cache = config.cache || new MelodiCache();
            this.inFlightRequests = new Map<string, Promise<any>>();

            this.interceptors = {
                request: [],
                response: []
            };
        }

        /**
         * Helper to serialize object into query string
         */
        serializeParams(params?: Record<string, any>): string {
            if (!params) return '';
            const searchParams = new URLSearchParams();

            const appendValue = (key: string, value: any): void => {
                if (value === null || value === undefined) return;
                if (Array.isArray(value)) {
                    value.forEach(item => appendValue(`${key}[]`, item));
                } else if (typeof value === 'object') {
                    searchParams.append(key, JSON.stringify(value));
                } else {
                    searchParams.append(key, String(value));
                }
            };

            for (const key of Object.keys(params)) {
                appendValue(key, params[key]);
            }

            const str = searchParams.toString();
            return str ? `?${str}` : '';
        }

        /**
         * Extract CSRF Token from meta tag or cookie
         */
        getCSRFToken(): string | null {
            if (typeof document === 'undefined') return null;
            const meta = document.querySelector('meta[name="csrf-token"]') as HTMLMetaElement | null;
            if (meta && meta.content) return meta.content;

            const match = document.cookie.match(/(?:^|;\s*)csrf_token=([^;]+)/);
            return match ? decodeURIComponent(match[1]) : null;
        }

        /**
         * Extract Bearer JWT token if stored
         */
        getBearerToken(): string | null {
            if (typeof window === 'undefined') return null;
            try {
                return window.localStorage.getItem('melodi_token') ||
                       window.sessionStorage.getItem('melodi_token') ||
                       null;
            } catch (e) {
                return null;
            }
        }

        /**
         * Display a Design System Toast notification if available
         */
        notify(message: string, variant: string = 'info', title: string = ''): void {
            if (typeof window === 'undefined') return;
            if (typeof window.showDsToast === 'function') {
                window.showDsToast(message, variant, title);
            } else if (window.melodi && window.melodi.Toast && typeof window.melodi.Toast.notify === 'function') {
                window.melodi.Toast.notify({ message, variant, title });
            } else {
                console.log(`[Notification ${variant.toUpperCase()}] ${title ? title + ': ' : ''}${message}`);
            }
        }

        /**
         * Core Request Method
         */
        async request<T = any>(endpoint: string, options: RequestOptions = {}): Promise<T> {
            let config: RequestOptions = { ...options };
            config.method = (config.method || 'GET').toUpperCase();
            config.headers = { ...config.headers };

            // Apply base URL & query params
            let url = endpoint;
            if (!url.startsWith('http://') && !url.startsWith('https://')) {
                url = `${this.baseURL}${url}`;
            }
            if (config.params) {
                const queryStr = this.serializeParams(config.params);
                if (queryStr) {
                    url += (url.includes('?') ? '&' : '?') + queryStr.replace(/^\?/, '');
                }
            }

            // Run Request Interceptors
            for (const interceptor of this.interceptors.request) {
                if (typeof interceptor === 'function') {
                    config = (await interceptor(config)) || config;
                }
            }

            // Prepare Headers
            if (!config.headers['Accept']) {
                config.headers['Accept'] = 'application/json';
            }
            if (!config.headers['X-Requested-With']) {
                config.headers['X-Requested-With'] = 'XMLHttpRequest';
            }

            const csrfToken = this.getCSRFToken();
            if (csrfToken && !config.headers['X-CSRF-Token']) {
                config.headers['X-CSRF-Token'] = csrfToken;
            }

            const bearerToken = this.getBearerToken();
            if (bearerToken && !config.headers['Authorization']) {
                config.headers['Authorization'] = `Bearer ${bearerToken}`;
            }

            // Body serialization
            if (config.body && typeof config.body === 'object') {
                const isSpecialBody = (typeof FormData !== 'undefined' && config.body instanceof FormData) ||
                                      (typeof Blob !== 'undefined' && config.body instanceof Blob) ||
                                      (typeof URLSearchParams !== 'undefined' && config.body instanceof URLSearchParams);

                if (!isSpecialBody) {
                    if (!config.headers['Content-Type']) {
                        config.headers['Content-Type'] = 'application/json';
                    }
                    config.body = JSON.stringify(config.body);
                }
            }

            config.credentials = config.credentials || 'same-origin';

            // ── Cache & In-Flight Deduplication Handling (for GET requests) ──
            const isGet = config.method === 'GET';
            const cacheOptions: CacheOptions | null = config.cache === true ? {} : (config.cache || null);
            const cacheKey = config.cacheKey || url;

            if (isGet && cacheOptions) {
                const strategy = cacheOptions.strategy || 'stale-while-revalidate';
                const storageDriver = cacheOptions.storage || 'memory';

                // Check cache
                const cachedData = await this.cache.get<T>(cacheKey, storageDriver);

                // Strategy 1: Cache-First
                if (strategy === 'cache-first' && cachedData !== null) {
                    return cachedData;
                }

                // Strategy 2: Stale-While-Revalidate
                if (strategy === 'stale-while-revalidate' && cachedData !== null) {
                    // Trigger background revalidation
                    this._executeFetchWithDeduplication<T>(url, config, cacheKey, cacheOptions)
                        .then(freshData => {
                            if (typeof cacheOptions.onUpdate === 'function') {
                                try {
                                    if (JSON.stringify(freshData) !== JSON.stringify(cachedData)) {
                                        cacheOptions.onUpdate(freshData);
                                    }
                                } catch (e) {
                                    cacheOptions.onUpdate(freshData);
                                }
                            }
                        })
                        .catch(err => console.debug('[MelodiAPI] SWR background revalidation error:', err));

                    // Return stale cached data immediately (0ms)
                    return cachedData;
                }
            }

            // Normal fetch with deduplication
            return this._executeFetchWithDeduplication<T>(url, config, cacheKey, cacheOptions);
        }

        async _executeFetchWithDeduplication<T = any>(
            url: string,
            config: RequestOptions,
            cacheKey: string,
            cacheOptions: CacheOptions | null
        ): Promise<T> {
            const isGet = config.method === 'GET';

            // Deduplicate concurrent in-flight GET requests
            if (isGet && this.inFlightRequests.has(cacheKey)) {
                return this.inFlightRequests.get(cacheKey)!;
            }

            const fetchPromise = this._executeRawFetch<T>(url, config, cacheKey, cacheOptions);

            if (isGet) {
                this.inFlightRequests.set(cacheKey, fetchPromise);
                const cleanup = () => this.inFlightRequests.delete(cacheKey);
                fetchPromise.then(cleanup, cleanup);
            }

            return fetchPromise;
        }

        async _executeRawFetch<T = any>(
            url: string,
            config: RequestOptions,
            cacheKey: string,
            cacheOptions: CacheOptions | null
        ): Promise<T> {
            // Setup Timeout via AbortController
            const timeout = config.timeout || this.defaultTimeout;
            let timeoutId: any = null;
            let controller: AbortController | null = null;

            // Prepare native fetch configuration.
            const nativeConfig: any = { ...config };
            const validFetchCacheEnums = ['default', 'no-store', 'reload', 'no-cache', 'force-cache', 'only-if-cached'];
            if (!validFetchCacheEnums.includes(nativeConfig.cache)) {
                delete nativeConfig.cache;
            }

            if (!nativeConfig.signal && timeout > 0) {
                controller = new AbortController();
                nativeConfig.signal = controller.signal;
                timeoutId = setTimeout(() => {
                    controller!.abort();
                }, timeout);
            }

            try {
                const response = await fetch(url, nativeConfig);

                if (timeoutId) clearTimeout(timeoutId);

                // Parse content
                let responseData: any;
                const contentType = response.headers.get('content-type') || '';
                if (contentType.includes('application/json')) {
                    responseData = await response.json();
                } else {
                    responseData = await response.text();
                }

                // Run Response Interceptors
                for (const interceptor of this.interceptors.response) {
                    if (typeof interceptor === 'function') {
                        responseData = (await interceptor(responseData, response)) || responseData;
                    }
                }

                // Check HTTP & Melodi Success Contract
                const isMelodiError = responseData && typeof responseData === 'object' && responseData.success === false;

                if (!response.ok || isMelodiError) {
                    const errorMsg = (responseData && responseData.error && responseData.error.message) ||
                                     (responseData && typeof responseData.error === 'string' && responseData.error) ||
                                     (responseData && responseData.message) ||
                                     `Request failed with status ${response.status}`;
                    const errorCode = (responseData && responseData.error && responseData.error.code) || 'REQUEST_FAILED';
                    const errorDetails = (responseData && responseData.error && responseData.error.details) || null;

                    const apiError = new MelodiAPIError(errorMsg, {
                        status: response.status,
                        code: errorCode,
                        details: errorDetails,
                        response: response,
                        data: responseData
                    });

                    // Trigger toast notification if requested
                    if (config.notifyOnError !== false) {
                        this.notify(errorMsg, 'danger', 'Erreur');
                    }

                    throw apiError;
                }

                // If cache options are active, store response
                if (config.method === 'GET' && cacheOptions) {
                    await this.cache.set(cacheKey, responseData, cacheOptions);
                }

                // Automatic cache invalidation on state-mutating requests (POST, PUT, PATCH, DELETE)
                if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(config.method!)) {
                    const cleanUrl = url.split('?')[0];
                    const segments = cleanUrl.split('/').filter(Boolean);
                    if (segments.length >= 2) {
                        const resourcePattern = `/${segments.slice(0, 2).join('/')}*`;
                        await this.cache.invalidatePattern(resourcePattern);
                    }

                    // Invalidate specified tags
                    if (Array.isArray(config.invalidateTags)) {
                        for (const tag of config.invalidateTags) {
                            await this.cache.invalidateTag(tag);
                        }
                    }
                }

                // Success notification if requested
                if (config.notifyOnSuccess) {
                    const msg = typeof config.notifyOnSuccess === 'string'
                        ? config.notifyOnSuccess
                        : ((responseData && responseData.message) || 'Opération réussie !');
                    this.notify(msg, 'success', 'Succès');
                }

                // Normalisation transparente pour compatibilité multi-conventions (res.data, res.data.success, res.success)
                if (responseData && typeof responseData === 'object') {
                    if (responseData.data && typeof responseData.data === 'object') {
                        if (!('success' in responseData.data)) {
                            Object.defineProperty(responseData.data, 'success', {
                                get() { return responseData.success !== false; },
                                configurable: true,
                                enumerable: false
                            });
                        }
                    } else if (!('data' in responseData)) {
                        Object.defineProperty(responseData, 'data', {
                            get() { return this; },
                            configurable: true,
                            enumerable: false
                        });
                    }
                }

                return responseData as T;

            } catch (err: any) {
                if (timeoutId) clearTimeout(timeoutId);

                if (err && err.name === 'AbortError') {
                    const timeoutErr = new MelodiAPIError(`Request timed out after ${timeout}ms`, {
                        status: 408,
                        code: 'TIMEOUT'
                    });
                    if (config.notifyOnError !== false) {
                        this.notify('La requête a expiré (délai dépassé).', 'danger', 'Timeout');
                    }
                    throw timeoutErr;
                }

                // Network-first fallback
                if (config.method === 'GET' && cacheOptions && cacheOptions.strategy === 'network-first') {
                    const fallbackData = await this.cache.get<T>(cacheKey, cacheOptions.storage || 'memory');
                    if (fallbackData !== null) {
                        console.warn('[MelodiAPI] Network failed, serving from network-first cache fallback:', err);
                        return fallbackData;
                    }
                }

                throw err;
            }
        }

        /* ── REST Method Shortcuts ────────────────────────────────────────── */
        get<T = any>(url: string, options: RequestOptions = {}): Promise<T> {
            return this.request<T>(url, { ...options, method: 'GET' });
        }

        post<T = any>(url: string, body: any = null, options: RequestOptions = {}): Promise<T> {
            return this.request<T>(url, { ...options, method: 'POST', body });
        }

        put<T = any>(url: string, body: any = null, options: RequestOptions = {}): Promise<T> {
            return this.request<T>(url, { ...options, method: 'PUT', body });
        }

        patch<T = any>(url: string, body: any = null, options: RequestOptions = {}): Promise<T> {
            return this.request<T>(url, { ...options, method: 'PATCH', body });
        }

        delete<T = any>(url: string, options: RequestOptions = {}): Promise<T> {
            return this.request<T>(url, { ...options, method: 'DELETE' });
        }

        upload<T = any>(url: string, formData: FormData, options: RequestOptions = {}): Promise<T> {
            return this.request<T>(url, {
                ...options,
                method: 'POST',
                body: formData
            });
        }
    }

    /* ═══════════════════════════════════════════════════════════════════════════
       4. MELODI SKELETON GENERATOR & CONTAINER TRANSITION TOOLKIT
       ═══════════════════════════════════════════════════════════════════════════ */
    class MelodiSkeleton {
        /**
         * Generate a table skeleton HTML string
         */
        table(options: TableSkeletonOptions = {}): string {
            const rows = options.rows || 5;
            const cols = options.cols || 4;
            const className = options.className || '';

            let theadThs = '';
            for (let c = 0; c < cols; c++) {
                theadThs += `<th><div class="ds-skeleton ds-skeleton-text ds-skeleton--w-50"></div></th>`;
            }

            let tbodyRows = '';
            for (let r = 0; r < rows; r++) {
                let tds = '';
                for (let c = 0; c < cols; c++) {
                    const widthClass = c === 0 ? 'ds-skeleton--w-75' : (c === cols - 1 ? 'ds-skeleton--w-33' : 'ds-skeleton--w-66');
                    tds += `<td><div class="ds-skeleton ds-skeleton-text ${widthClass}"></div></td>`;
                }
                tbodyRows += `<tr>${tds}</tr>`;
            }

            return `
                <table class="ds-skeleton-table ${className}" aria-hidden="true">
                    <thead><tr>${theadThs}</tr></thead>
                    <tbody>${tbodyRows}</tbody>
                </table>
            `;
        }

        /**
         * Generate a card skeleton HTML string
         */
        card(options: CardSkeletonOptions = {}): string {
            const className = options.className || '';
            const withImage = options.withImage || false;

            return `
                <div class="ds-skeleton-card ${className}" aria-hidden="true">
                    ${withImage ? '<div class="ds-skeleton ds-skeleton-thumbnail"></div>' : ''}
                    <div class="ds-skeleton-card__header">
                        <div class="ds-skeleton ds-skeleton-avatar ds-skeleton-avatar-md"></div>
                        <div style="flex: 1;">
                            <div class="ds-skeleton ds-skeleton-title" style="margin-bottom: 0.35rem;"></div>
                            <div class="ds-skeleton ds-skeleton-subtitle" style="margin-bottom: 0;"></div>
                        </div>
                    </div>
                    <div class="ds-skeleton-card__body">
                        <div class="ds-skeleton ds-skeleton-text ds-skeleton--w-100"></div>
                        <div class="ds-skeleton ds-skeleton-text ds-skeleton--w-75"></div>
                        <div class="ds-skeleton ds-skeleton-text ds-skeleton--w-50"></div>
                    </div>
                    <div class="ds-skeleton-card__footer">
                        <div class="ds-skeleton ds-skeleton-button"></div>
                    </div>
                </div>
            `;
        }

        /**
         * Generate a list skeleton HTML string
         */
        list(options: ListSkeletonOptions = {}): string {
            const items = options.items || 4;
            const className = options.className || '';

            let html = `<div class="ds-skeleton-list ${className}" aria-hidden="true">`;
            for (let i = 0; i < items; i++) {
                html += `
                    <div class="ds-skeleton-list-item">
                        <div class="ds-skeleton ds-skeleton-avatar ds-skeleton-avatar-sm"></div>
                        <div class="ds-skeleton-list-item__content">
                            <div class="ds-skeleton ds-skeleton-text ds-skeleton--w-50"></div>
                            <div class="ds-skeleton ds-skeleton-text ds-skeleton--w-33"></div>
                        </div>
                        <div class="ds-skeleton ds-skeleton-badge"></div>
                    </div>
                `;
            }
            html += `</div>`;
            return html;
        }

        /**
         * Generate a form skeleton HTML string
         */
        form(options: FormSkeletonOptions = {}): string {
            const fields = options.fields || 3;
            const className = options.className || '';

            let html = `<div class="ds-skeleton-form ${className}" aria-hidden="true">`;
            for (let i = 0; i < fields; i++) {
                html += `
                    <div class="ds-skeleton-form__field">
                        <div class="ds-skeleton ds-skeleton-text ds-skeleton--w-25"></div>
                        <div class="ds-skeleton ds-skeleton-input"></div>
                    </div>
                `;
            }
            html += `
                <div style="margin-top: 1rem; display: flex; gap: 0.5rem; justify-content: flex-end;">
                    <div class="ds-skeleton ds-skeleton-button ds-skeleton--w-25"></div>
                </div>
            </div>`;
            return html;
        }

        /**
         * Generate a KPI stat card skeleton HTML string
         */
        stat(options: StatSkeletonOptions = {}): string {
            const className = options.className || '';
            return `
                <div class="ds-skeleton-stat ${className}" aria-hidden="true">
                    <div class="ds-skeleton-stat__top">
                        <div class="ds-skeleton ds-skeleton-text ds-skeleton--w-50"></div>
                        <div class="ds-skeleton ds-skeleton-avatar ds-skeleton-avatar-sm"></div>
                    </div>
                    <div class="ds-skeleton-stat__number"></div>
                    <div class="ds-skeleton ds-skeleton-text ds-skeleton--w-33"></div>
                </div>
            `;
        }

        /**
         * Wrap an asynchronous operation with automatic skeleton loading & transition
         */
        async wrap<T = any>(
            containerOrSelector: string | HTMLElement,
            asyncCallback: () => Promise<T>,
            options: SkeletonWrapOptions = {}
        ): Promise<T> {
            const container = typeof containerOrSelector === 'string'
                ? document.querySelector(containerOrSelector) as HTMLElement | null
                : containerOrSelector;

            if (!container) {
                console.warn('[MelodiSkeleton.wrap] Container not found:', containerOrSelector);
                return await asyncCallback();
            }

            container.classList.add('ds-loading-wrapper');
            container.classList.add('is-loading');
            container.setAttribute('data-loading', 'true');

            // Find or inject skeleton container
            let skeletonEl = container.querySelector('.ds-skeleton-target') as HTMLElement | null;

            if (!skeletonEl && options.preset) {
                skeletonEl = document.createElement('div');
                skeletonEl.className = 'ds-skeleton-target';
                const presetFunc = (this as any)[options.preset];
                if (typeof presetFunc === 'function') {
                    skeletonEl.innerHTML = presetFunc.call(this, options);
                }
                container.prepend(skeletonEl);
            }

            try {
                const result = await asyncCallback();
                return result;
            } finally {
                container.classList.remove('is-loading');
                container.removeAttribute('data-loading');
                if (skeletonEl && options.removeSkeletonOnComplete) {
                    skeletonEl.remove();
                }
            }
        }
    }

    /* ═══════════════════════════════════════════════════════════════════════════
       5. INSTANTIATION & GLOBAL EXPORTS
       ═══════════════════════════════════════════════════════════════════════════ */
    const defaultCache = new MelodiCache();
    const defaultApi = new MelodiAPI({ cache: defaultCache });
    const defaultSkeleton = new MelodiSkeleton();

    // Export Classes to global
    global.MelodiAPIError = MelodiAPIError;
    global.MelodiCache = MelodiCache;
    global.MelodiAPI = MelodiAPI;
    global.MelodiSkeleton = MelodiSkeleton;

    // Attach to window.melodi and window.mljs namespaces
    global.melodi = global.melodi || {};
    global.melodi.api = defaultApi;
    global.melodi.cache = defaultCache;
    global.melodi.skeleton = defaultSkeleton;

    global.mljs = global.mljs || {};
    global.mljs.api = defaultApi;
    global.mljs.cache = defaultCache;
    global.mljs.skeleton = defaultSkeleton;

})(typeof window !== 'undefined' ? window : (typeof globalThis !== 'undefined' ? globalThis : this));
