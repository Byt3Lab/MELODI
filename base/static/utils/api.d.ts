/**
 * MELODI ERP — Universal Frontend API Client Type Definitions
 */

export interface MelodiAPIErrorOptions {
    status?: number;
    code?: string;
    details?: any;
    response?: Response | null;
    data?: any;
}

export declare class MelodiAPIError extends Error {
    status: number;
    code: string;
    details: any;
    response: Response | null;
    data: any;
    constructor(message: string, options?: MelodiAPIErrorOptions);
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

export declare class MelodiCache {
    prefix: string;
    memoryStore: Map<string, CacheEntry>;
    customAdapters: Map<string, CacheAdapter>;
    defaultTTL: number;
    statsData: CacheStatsData;

    constructor(options?: { prefix?: string; defaultTTL?: number });
    registerAdapter(name: string, adapter: CacheAdapter): void;
    get<T = any>(key: string, storageDriver?: string): Promise<T | null>;
    set<T = any>(key: string, data: T, options?: CacheSetOptions): Promise<T>;
    delete(key: string, storageDriver?: string): Promise<void>;
    invalidateTag(tag: string): Promise<void>;
    invalidatePattern(pattern: string): Promise<void>;
    clear(storageDriver?: string): Promise<void>;
    stats(): CacheStats;
}

export interface MelodiAPIConfig {
    baseURL?: string;
    defaultTimeout?: number;
    cache?: MelodiCache;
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

export declare class MelodiAPI {
    baseURL: string;
    defaultTimeout: number;
    cache: MelodiCache;
    inFlightRequests: Map<string, Promise<any>>;
    interceptors: {
        request: RequestInterceptor[];
        response: ResponseInterceptor[];
    };

    constructor(config?: MelodiAPIConfig);
    serializeParams(params?: Record<string, any>): string;
    getCSRFToken(): string | null;
    getBearerToken(): string | null;
    notify(message: string, variant?: string, title?: string): void;
    request<T = any>(endpoint: string, options?: RequestOptions): Promise<T>;
    get<T = any>(url: string, options?: RequestOptions): Promise<T>;
    post<T = any>(url: string, body?: any, options?: RequestOptions): Promise<T>;
    put<T = any>(url: string, body?: any, options?: RequestOptions): Promise<T>;
    patch<T = any>(url: string, body?: any, options?: RequestOptions): Promise<T>;
    delete<T = any>(url: string, options?: RequestOptions): Promise<T>;
    upload<T = any>(url: string, formData: FormData, options?: RequestOptions): Promise<T>;
}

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

export declare class MelodiSkeleton {
    table(options?: TableSkeletonOptions): string;
    card(options?: CardSkeletonOptions): string;
    list(options?: ListSkeletonOptions): string;
    form(options?: FormSkeletonOptions): string;
    stat(options?: StatSkeletonOptions): string;
    wrap<T = any>(
        containerOrSelector: string | HTMLElement,
        asyncCallback: () => Promise<T>,
        options?: SkeletonWrapOptions
    ): Promise<T>;
}

export declare const api: MelodiAPI;
export declare const cache: MelodiCache;
export declare const skeleton: MelodiSkeleton;

declare global {
    interface Window {
        MelodiAPIError: typeof MelodiAPIError;
        MelodiCache: typeof MelodiCache;
        MelodiAPI: typeof MelodiAPI;
        MelodiSkeleton: typeof MelodiSkeleton;
        melodi: {
            api: MelodiAPI;
            cache: MelodiCache;
            skeleton: MelodiSkeleton;
            Toast?: {
                notify: (opts: { message: string; variant?: string; title?: string }) => void;
            };
            [key: string]: any;
        };
        mljs: {
            api: MelodiAPI;
            cache: MelodiCache;
            skeleton: MelodiSkeleton;
            [key: string]: any;
        };
        showDsToast?: (message: string, variant?: string, title?: string) => void;
    }
}
