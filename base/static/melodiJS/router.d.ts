import { MelodiJS, Plugin, ComponentDef } from './melodijs.js';
export type AsyncComponentLoader = () => Promise<ComponentDef | {
    default: ComponentDef;
}>;
export interface RouteDef {
    path: string;
    name?: string;
    component: ComponentDef | AsyncComponentLoader;
    children?: RouteDef[];
    transition?: string;
    meta?: Record<string, any>;
}
export interface ProgressOptions {
    enabled?: boolean;
    color?: string;
    errorColor?: string;
    height?: string | number;
    speed?: number;
    trickleSpeed?: number;
    minimum?: number;
    showSpinner?: boolean;
    zIndex?: number;
    className?: string;
    timeout?: number;
}
export interface ScrollPosition {
    top?: number;
    left?: number;
    behavior?: ScrollBehavior;
}
export type ScrollBehaviorHandler = (to: string, from: string | null, savedPosition: ScrollPosition | null) => ScrollPosition | false | void;
export interface RouterOptions {
    routes: RouteDef[];
    mode?: 'hash' | 'history';
    base?: string;
    progress?: boolean | ProgressOptions;
    scrollBehavior?: boolean | 'top' | ScrollBehaviorHandler;
}
export type NavigationEventName = 'navigation:start' | 'navigation:complete' | 'navigation:cancelled' | 'navigation:error';
export interface NavigationEventPayload {
    to: string;
    from: string | null;
    navigationId: number;
    reason?: string;
    error?: any;
}
export type NavigationEventHandler = (payload: NavigationEventPayload) => void;
export type NavigationBeforeGuard = (to: string, from: string, next: (pathOrAction?: string | false) => void) => any;
export type NavigationAfterHook = (to: string, from: string | null) => void;
/**
 * Built-in YouTube-inspired top navigation progress bar.
 * Zero external dependencies, direct DOM updates.
 */
export declare class NavigationProgress {
    options: Required<ProgressOptions>;
    status: number | null;
    isActive: boolean;
    private _container;
    private _bar;
    private _spinner;
    private _trickleTimer;
    private _fadeTimer;
    private _watchdogTimer;
    private _isErrorState;
    constructor(options?: boolean | ProgressOptions);
    configure(options: Partial<ProgressOptions>): this;
    start(): this;
    set(n: number): this;
    inc(amount?: number): this;
    done(force?: boolean): this;
    fail(): this;
    destroy(): void;
    private _clearTrickleAndWatchdog;
    private _clearTimers;
    private _ensureDOM;
    private _applyStyles;
}
export declare class MelodiRouter implements Plugin {
    routes: RouteDef[];
    mode: 'hash' | 'history';
    base: string;
    progress: NavigationProgress;
    scrollBehavior: boolean | 'top' | ScrollBehaviorHandler;
    currentRoute: any;
    setRoute: any;
    params: any;
    setParams: any;
    query: any;
    setQuery: any;
    matched: any;
    setMatched: any;
    beforeEachHook: NavigationBeforeGuard | null;
    private _afterEachHooks;
    private _eventListeners;
    private _navigationId;
    private _activeNav;
    private _committedTargetKey;
    private _initialized;
    private _pendingMounts;
    private _resolvedComponents;
    private _scrollPositions;
    private _popstateListener;
    private _hashchangeListener;
    private _ignoreNextHashChange;
    constructor(options: RouterOptions);
    private _normalizeBase;
    beforeEach(hook: NavigationBeforeGuard): void;
    afterEach(hook: NavigationAfterHook): () => void;
    on(event: NavigationEventName, handler: NavigationEventHandler): () => void;
    off(event: NavigationEventName, handler: NavigationEventHandler): void;
    private _emit;
    install(app: MelodiJS): void;
    destroy(): void;
    _getCurrentPath(): string;
    _getCurrentQueryString(): string;
    _getCurrentQuery(explicitQueryString?: string): Record<string, string>;
    private _parseTarget;
    push(path: string): void;
    replace(path: string): void;
    private _commitBrowserUrl;
    back(): void;
    forward(): void;
    go(delta: number): void;
    _registerPendingMount(promise: Promise<any>): void;
    private _waitForPendingMounts;
    private _isAsyncLoader;
    private _resolveRouteComponents;
    _getResolvedComponent(route: RouteDef): ComponentDef;
    _handleRouteChange(explicitTarget?: string, isInitial?: boolean, historyAction?: 'push' | 'replace' | 'pop'): void;
    private _applyScroll;
    private _commitNavigation;
    private _handleNavigationError;
    _matchRoute(path: string): {
        matched: RouteDef[];
        params: Record<string, string>;
    };
    _extractParams(pattern: string, path: string, partial?: boolean): Record<string, string> | null;
    _createRouterLink(): ComponentDef;
    _createRouterView(app: MelodiJS): ComponentDef;
}
