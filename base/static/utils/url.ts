// @ts-nocheck
/**
 * MELODI ERP — Universal URL Formatting & Asset Versioning Helper (_url)
 * TypeScript Source
 * 
 * Provides:
 * 1. window._url(scope, options)
 * 2. window.melodi._url(scope, options)
 * 3. window.melodi.urlRegistry
 * 4. ESM exports for modular import
 */

export type ScopeHandler = (options: Record<string, any>) => string;

declare global {
    interface Window {
        _url?: typeof _url;
        melodi: {
            _url?: typeof _url;
            urlRegistry?: UrlRegistry;
            app_version?: string;
            [key: string]: any;
        };
    }
}

/**
 * Validates and normalizes static path segments.
 * Prevents directory traversal (e.g. '..').
 */
export function validateAndNormalizePath(rawPath: any): string {
    if (rawPath === null || rawPath === undefined) {
        throw new Error("Missing required option 'path'");
    }

    if (Array.isArray(rawPath)) {
        if (rawPath.length === 0) {
            throw new Error("Path cannot be empty");
        }
        const segments: string[] = [];
        for (const item of rawPath) {
            if (item === null || item === undefined) continue;
            const itemStr = String(item).trim();
            const parts = itemStr.replace(/\\/g, "/").split("/").map(p => p.trim()).filter(Boolean);
            for (const p of parts) {
                if (p === "..") {
                    throw new Error("Path traversal prohibited");
                }
                if (p !== ".") {
                    segments.push(encodeURIComponent(p));
                }
            }
        }
        if (segments.length === 0) {
            throw new Error("Path cannot be empty");
        }
        return segments.join("/");
    } else if (typeof rawPath === "string") {
        const rawStr = rawPath.trim();
        if (!rawStr) {
            throw new Error("Path cannot be empty");
        }
        const parts = rawStr.replace(/\\/g, "/").split("/").map(p => p.trim()).filter(Boolean);
        const segments: string[] = [];
        for (const p of parts) {
            if (p === "..") {
                throw new Error("Path traversal prohibited");
            }
            if (p !== ".") {
                segments.push(encodeURIComponent(p));
            }
        }
        if (segments.length === 0) {
            throw new Error("Path cannot be empty");
        }
        return segments.join("/");
    } else {
        throw new TypeError("The 'path' option must be a string or an array of path segments");
    }
}

/**
 * Resolves static asset URLs.
 */
export function resolveStaticUrl(options: Record<string, any>): string {
    if (!options || typeof options !== "object") {
        throw new TypeError("Options must be an object");
    }
    if (!("module" in options) || options.module === null || options.module === undefined) {
        throw new Error("Missing required option 'module'");
    }
    const module = options.module;
    if (typeof module !== "string") {
        throw new TypeError("The 'module' option must be a string");
    }
    const moduleClean = module.trim();
    if (!moduleClean) {
        throw new Error("Module name cannot be empty");
    }
    const illegalChars = [" ", "\t", "\n", "\r", "?", "&", "#", "=", "/", "\\", ".."];
    for (const c of illegalChars) {
        if (moduleClean.includes(c)) {
            throw new Error("Invalid module name");
        }
    }

    if (!("path" in options) || options.path === null || options.path === undefined) {
        throw new Error("Missing required option 'path'");
    }
    const cleanPath = validateAndNormalizePath(options.path);

    const vOverride = options.v !== undefined ? options.v : options.version;
    let versionToken: string;
    if (vOverride !== undefined && vOverride !== null) {
        versionToken = encodeURIComponent(String(vOverride).trim());
    } else {
        const defaultVer = (typeof window !== "undefined" && window.melodi && window.melodi.app_version) ? window.melodi.app_version : "1.0.0";
        versionToken = encodeURIComponent(defaultVer);
    }

    return `/static/${moduleClean}/${cleanPath}?v=${versionToken}`;
}

/**
 * Resolves system icon URLs.
 */
export function resolveIconsUrl(options: Record<string, any>): string {
    if (!options || typeof options !== "object") {
        throw new TypeError("Options must be an object");
    }
    if (!("name" in options) || options.name === null || options.name === undefined) {
        throw new Error("Missing required option 'name'");
    }
    const name = options.name;
    if (typeof name !== "string") {
        throw new TypeError("The 'name' option must be a string");
    }
    let nameClean = name.trim();
    if (nameClean.toLowerCase().endsWith(".svg")) {
        nameClean = nameClean.slice(0, -4).trim();
    }
    const parts = nameClean.replace(/\\/g, "/").split("/").map(p => p.trim()).filter(Boolean);
    const safeParts = parts.filter(p => p !== ".." && p !== ".");
    nameClean = safeParts.join("/");
    if (!nameClean) {
        throw new Error("Icon name cannot be empty");
    }

    if (options.raw === true) {
        const v = options.v !== undefined ? options.v : options.version;
        if (v !== undefined && v !== null) {
            return `/static/base/icons/${nameClean}.svg?v=${encodeURIComponent(String(v).trim())}`;
        }
        return `/static/base/icons/${nameClean}.svg`;
    }

    const fill = options.fill !== undefined ? options.fill : options.color;
    let fillStr: string | null = null;
    if (fill !== undefined && fill !== null) {
        const fillRaw = String(fill).trim();
        if (fillRaw) {
            if (fillRaw.startsWith("#")) {
                fillStr = "%23" + encodeURIComponent(fillRaw.slice(1));
            } else if (fillRaw.startsWith("%23")) {
                fillStr = "%23" + encodeURIComponent(fillRaw.slice(3));
            } else {
                fillStr = encodeURIComponent(fillRaw);
            }
        }
    }

    const size = options.size;
    let sizeStr: string | null = null;
    if (size !== undefined && size !== null) {
        let s = String(size).trim();
        if (s.toLowerCase().endsWith("px")) {
            s = s.slice(0, -2).trim();
        }
        if (s) {
            sizeStr = encodeURIComponent(s);
        }
    }

    const params: string[] = [`name=${nameClean.split("/").map(encodeURIComponent).join("/")}`];
    if (fillStr !== null) {
        params.push(`fill=${fillStr}`);
    }
    if (sizeStr !== null) {
        params.push(`size=${sizeStr}`);
    }

    return `/static_base_icons?${params.join("&")}`;
}

/**
 * Extensible scope registry for formatting URLs across MELODI.
 */
export class UrlRegistry {
    private _scopes: Map<string, ScopeHandler>;

    constructor(registerDefaults: boolean = true) {
        this._scopes = new Map();
        if (registerDefaults) {
            this.registerScope("static", resolveStaticUrl);
            this.registerScope("icons", resolveIconsUrl);
        }
    }

    registerScope(scope: string, handler: ScopeHandler, overwrite: boolean = false): void {
        if (typeof scope !== "string") {
            throw new TypeError("Scope must be a string");
        }
        const cleanScope = scope.trim();
        if (!cleanScope) {
            throw new Error("Scope cannot be empty");
        }
        if (typeof handler !== "function") {
            throw new TypeError("Scope handler must be a function");
        }
        if (this._scopes.has(cleanScope) && !overwrite) {
            throw new Error(`Scope '${cleanScope}' is already registered`);
        }
        this._scopes.set(cleanScope, handler);
    }

    hasScope(scope: string): boolean {
        if (typeof scope !== "string") return false;
        return this._scopes.has(scope.trim());
    }

    listScopes(): string[] {
        return Array.from(this._scopes.keys());
    }

    unregisterScope(scope: string): boolean {
        if (typeof scope !== "string") return false;
        return this._scopes.delete(scope.trim());
    }

    formatUrl(scope: string, options: Record<string, any>): string {
        if (typeof scope !== "string") {
            throw new TypeError("Scope must be a string");
        }
        const cleanScope = scope.trim();
        if (!cleanScope) {
            throw new Error("Scope cannot be empty");
        }
        if (!options || typeof options !== "object" || Array.isArray(options)) {
            throw new TypeError("Options must be an object");
        }
        const handler = this._scopes.get(cleanScope);
        if (!handler) {
            throw new Error(`Unknown scope: '${cleanScope}'`);
        }
        return handler(options);
    }

    resolve(scope: string, options: Record<string, any>): string {
        return this.formatUrl(scope, options);
    }
}

// Global default singleton registry
export const urlRegistry = new UrlRegistry();

/**
 * Universal URL helper function.
 */
export function _url(scope: string, options: Record<string, any>): string {
    return urlRegistry.formatUrl(scope, options);
}

// Convenience delegation on the function itself
_url.registerScope = (scope: string, handler: ScopeHandler, overwrite: boolean = false) => {
    urlRegistry.registerScope(scope, handler, overwrite);
};
_url.hasScope = (scope: string) => urlRegistry.hasScope(scope);
_url.listScopes = () => urlRegistry.listScopes();
_url.unregisterScope = (scope: string) => urlRegistry.unregisterScope(scope);
_url.registry = urlRegistry;

export function registerScope(scope: string, handler: ScopeHandler, overwrite: boolean = false): void {
    urlRegistry.registerScope(scope, handler, overwrite);
}

// Global browser window attachment
if (typeof window !== "undefined") {
    window._url = _url;
    window.melodi = window.melodi || ({} as any);
    window.melodi._url = _url;
    window.melodi.urlRegistry = urlRegistry;
}

export default _url;
