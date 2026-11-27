// @ts-nocheck
/**
 * MELODI ERP — Client-Side User Permissions Engine
 * TypeScript Source
 * 
 * Provides:
 * 1. window.melodi.user_permission (Active user permissions inspector)
 * 2. has_permission(permission, matchMode) (Exact & wildcard matching, is_sudo bypass)
 * 3. has_rule(rule, matchMode) (Alias for has_permission)
 */

export {};

interface UserPermissionData {
    user_id: string | null;
    username: string | null;
    is_sudo: boolean;
    permissions: string[];
    modules: string[];
}

declare global {
    interface Window {
        MelodiUserPermission?: typeof UserPermission;
        melodi: {
            user_permission?: UserPermission;
            user_permissions?: UserPermission;
            has_permission?: (permission: string | string[], matchMode?: 'any' | 'all') => boolean;
            has_rule?: (rule: string | string[], matchMode?: 'any' | 'all') => boolean;
            [key: string]: any;
        };
    }
}

class UserPermission {
    user_id: string | null;
    username: string | null;
    is_sudo: boolean;
    permissions: string[];
    modules: string[];
    private _permissionSet: Set<string>;

    constructor(data: Partial<UserPermissionData> = {}) {
        this.user_id = data.user_id ?? null;
        this.username = data.username ?? null;
        this.is_sudo = Boolean(data.is_sudo);
        this.permissions = Array.isArray(data.permissions) ? [...data.permissions] : [];
        this.modules = Array.isArray(data.modules) ? [...data.modules] : [];
        this._permissionSet = new Set(this.permissions);
    }

    /**
     * Vérifie si l'utilisateur possède la permission demandée.
     * 
     * Règles de résolution :
     * - Si is_sudo === true : retourne systématiquement true (contournement super-administrateur).
     * - Si permission est un tableau :
     *     - matchMode === 'all' : vérifie que TOUTES les permissions du tableau sont accordées.
     *     - matchMode === 'any' (défaut) : vérifie qu'AU MOINS UNE permission est accordée.
     * - Correspondance exacte (ex: 'base.users:create').
     * - Wildcard global ('*').
     * - Wildcard par ressource (ex: 'base.users:*' autorise 'base.users:create').
     */
    has_permission(permission: string | string[], matchMode: 'any' | 'all' = 'any'): boolean {
        if (this.is_sudo) {
            return true;
        }

        if (Array.isArray(permission)) {
            if (permission.length === 0) return true;
            if (matchMode === 'all') {
                return permission.every(p => this.has_permission(p));
            }
            return permission.some(p => this.has_permission(p));
        }

        if (!permission || typeof permission !== 'string') {
            return false;
        }

        const clean = permission.trim();
        if (this._permissionSet.has(clean) || this._permissionSet.has('*')) {
            return true;
        }

        // Vérification Wildcard (ex: 'base.users:*' autorise 'base.users:create')
        const parts = clean.split(':');
        if (parts.length === 2) {
            const wildcard = `${parts[0]}:*`;
            if (this._permissionSet.has(wildcard)) {
                return true;
            }
        }

        return false;
    }

    /**
     * Alias strict pour has_permission.
     */
    has_rule(rule: string | string[], matchMode: 'any' | 'all' = 'any'): boolean {
        return this.has_permission(rule, matchMode);
    }

    /**
     * Helper pratique : vérifie si toutes les permissions données sont accordées.
     */
    has_all_permissions(permissions: string[]): boolean {
        return this.has_permission(permissions, 'all');
    }

    /**
     * Helper pratique : vérifie si au moins une des permissions données est accordée.
     */
    has_any_permission(permissions: string[]): boolean {
        return this.has_permission(permissions, 'any');
    }

    /**
     * Helper alias : can(permission).
     */
    can(permission: string | string[]): boolean {
        return this.has_permission(permission);
    }

    /**
     * Recharge les données à partir du DOM ou d'un objet de données.
     */
    hydrate(data?: Partial<UserPermissionData>): void {
        let incoming = data;
        if (!incoming && typeof document !== 'undefined') {
            const el = document.getElementById('__MELODI_USER_PERMISSIONS__');
            if (el && el.textContent) {
                try {
                    incoming = JSON.parse(el.textContent);
                } catch (e) {
                    console.error('[MELODI] Erreur lors du parsing de __MELODI_USER_PERMISSIONS__:', e);
                }
            }
        }

        if (incoming) {
            this.user_id = incoming.user_id ?? this.user_id;
            this.username = incoming.username ?? this.username;
            this.is_sudo = incoming.is_sudo !== undefined ? Boolean(incoming.is_sudo) : this.is_sudo;
            this.permissions = Array.isArray(incoming.permissions) ? [...incoming.permissions] : this.permissions;
            this.modules = Array.isArray(incoming.modules) ? [...incoming.modules] : this.modules;
            this._permissionSet = new Set(this.permissions);
        }
    }
}

// Initialisation globale automatique
(function initUserPermissions() {
    let initialData: Partial<UserPermissionData> = {};
    if (typeof document !== 'undefined') {
        const el = document.getElementById('__MELODI_USER_PERMISSIONS__');
        if (el && el.textContent) {
            try {
                initialData = JSON.parse(el.textContent);
            } catch (e) {
                console.error('[MELODI] Erreur lors du parsing initial de __MELODI_USER_PERMISSIONS__:', e);
            }
        }
    }

    const instance = new UserPermission(initialData);

    if (typeof window !== 'undefined') {
        window.melodi = window.melodi || ({} as any);
        window.melodi.user_permission = instance;
        window.melodi.user_permissions = instance;
        window.melodi.has_permission = instance.has_permission.bind(instance);
        window.melodi.has_rule = instance.has_rule.bind(instance);
        window.MelodiUserPermission = UserPermission;

        // Si le script est exécuté avant que le DOM ne contienne le tag JSON,
        // on tente une ré-hydratation automatique à DOMContentLoaded.
        if (typeof document !== 'undefined' && document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => {
                if (instance.permissions.length === 0 && !instance.is_sudo) {
                    instance.hydrate();
                }
            });
        }
    }
})();
