var __assign = (this && this.__assign) || function () {
    __assign = Object.assign || function(t) {
        for (var s, i = 1, n = arguments.length; i < n; i++) {
            s = arguments[i];
            for (var p in s) if (Object.prototype.hasOwnProperty.call(s, p))
                t[p] = s[p];
        }
        return t;
    };
    return __assign.apply(this, arguments);
};
var __awaiter = (this && this.__awaiter) || function (thisArg, _arguments, P, generator) {
    function adopt(value) { return value instanceof P ? value : new P(function (resolve) { resolve(value); }); }
    return new (P || (P = Promise))(function (resolve, reject) {
        function fulfilled(value) { try { step(generator.next(value)); } catch (e) { reject(e); } }
        function rejected(value) { try { step(generator["throw"](value)); } catch (e) { reject(e); } }
        function step(result) { result.done ? resolve(result.value) : adopt(result.value).then(fulfilled, rejected); }
        step((generator = generator.apply(thisArg, _arguments || [])).next());
    });
};
var __generator = (this && this.__generator) || function (thisArg, body) {
    var _ = { label: 0, sent: function() { if (t[0] & 1) throw t[1]; return t[1]; }, trys: [], ops: [] }, f, y, t, g = Object.create((typeof Iterator === "function" ? Iterator : Object).prototype);
    return g.next = verb(0), g["throw"] = verb(1), g["return"] = verb(2), typeof Symbol === "function" && (g[Symbol.iterator] = function() { return this; }), g;
    function verb(n) { return function (v) { return step([n, v]); }; }
    function step(op) {
        if (f) throw new TypeError("Generator is already executing.");
        while (g && (g = 0, op[0] && (_ = 0)), _) try {
            if (f = 1, y && (t = op[0] & 2 ? y["return"] : op[0] ? y["throw"] || ((t = y["return"]) && t.call(y), 0) : y.next) && !(t = t.call(y, op[1])).done) return t;
            if (y = 0, t) op = [op[0] & 2, t.value];
            switch (op[0]) {
                case 0: case 1: t = op; break;
                case 4: _.label++; return { value: op[1], done: false };
                case 5: _.label++; y = op[1]; op = [0]; continue;
                case 7: op = _.ops.pop(); _.trys.pop(); continue;
                default:
                    if (!(t = _.trys, t = t.length > 0 && t[t.length - 1]) && (op[0] === 6 || op[0] === 2)) { _ = 0; continue; }
                    if (op[0] === 3 && (!t || (op[1] > t[0] && op[1] < t[3]))) { _.label = op[1]; break; }
                    if (op[0] === 6 && _.label < t[1]) { _.label = t[1]; t = op; break; }
                    if (t && _.label < t[2]) { _.label = t[2]; _.ops.push(op); break; }
                    if (t[2]) _.ops.pop();
                    _.trys.pop(); continue;
            }
            op = body.call(thisArg, _);
        } catch (e) { op = [6, e]; y = 0; } finally { f = t = 0; }
        if (op[0] & 5) throw op[1]; return { value: op[0] ? op[1] : void 0, done: true };
    }
};
var __read = (this && this.__read) || function (o, n) {
    var m = typeof Symbol === "function" && o[Symbol.iterator];
    if (!m) return o;
    var i = m.call(o), r, ar = [], e;
    try {
        while ((n === void 0 || n-- > 0) && !(r = i.next()).done) ar.push(r.value);
    }
    catch (error) { e = { error: error }; }
    finally {
        try {
            if (r && !r.done && (m = i["return"])) m.call(i);
        }
        finally { if (e) throw e.error; }
    }
    return ar;
};
var __values = (this && this.__values) || function(o) {
    var s = typeof Symbol === "function" && Symbol.iterator, m = s && o[s], i = 0;
    if (m) return m.call(o);
    if (o && typeof o.length === "number") return {
        next: function () {
            if (o && i >= o.length) o = void 0;
            return { value: o && o[i++], done: !o };
        }
    };
    throw new TypeError(s ? "Object is not iterable." : "Symbol.iterator is not defined.");
};
import { Component } from './melodijs.js';
var DEFAULT_PROGRESS_OPTIONS = {
    enabled: true,
    color: '#ff0000',
    errorColor: '#ef4444',
    height: '2px',
    speed: 200,
    trickleSpeed: 200,
    minimum: 0.08,
    showSpinner: false,
    zIndex: 99999,
    className: '',
    timeout: 15000
};
/**
 * Built-in YouTube-inspired top navigation progress bar.
 * Zero external dependencies, direct DOM updates.
 */
var NavigationProgress = /** @class */ (function () {
    function NavigationProgress(options) {
        this.status = null;
        this.isActive = false;
        this._container = null;
        this._bar = null;
        this._spinner = null;
        this._trickleTimer = null;
        this._fadeTimer = null;
        this._watchdogTimer = null;
        this._isErrorState = false;
        if (typeof options === 'boolean') {
            this.options = __assign(__assign({}, DEFAULT_PROGRESS_OPTIONS), { enabled: options });
        }
        else {
            this.options = __assign(__assign({}, DEFAULT_PROGRESS_OPTIONS), (options || {}));
        }
    }
    NavigationProgress.prototype.configure = function (options) {
        this.options = __assign(__assign({}, this.options), options);
        this._applyStyles();
        return this;
    };
    NavigationProgress.prototype.start = function () {
        var _this = this;
        if (!this.options.enabled || typeof document === 'undefined')
            return this;
        this._clearTimers();
        this._isErrorState = false;
        this._ensureDOM();
        this.isActive = true;
        if (this._container) {
            this._container.classList.remove('melodi-progress-error');
            this._container.classList.add('melodi-progress-active');
            this._container.style.opacity = '1';
        }
        if (this._bar) {
            this._bar.style.backgroundColor = this.options.color;
        }
        // Reset to 0 without transition if restarting, then jump to minimum
        this.set(this.options.minimum);
        // Start progressive non-linear trickle
        if (this.options.trickleSpeed > 0) {
            this._trickleTimer = setInterval(function () {
                if (_this.isActive) {
                    _this.inc();
                }
            }, this.options.trickleSpeed);
        }
        // Watchdog timer to prevent stuck animations
        if (this.options.timeout > 0) {
            this._watchdogTimer = setTimeout(function () {
                if (_this.isActive) {
                    _this.done();
                }
            }, this.options.timeout);
        }
        return this;
    };
    NavigationProgress.prototype.set = function (n) {
        if (!this.options.enabled || typeof document === 'undefined')
            return this;
        this._ensureDOM();
        var clamped = Math.max(this.options.minimum, Math.min(1, n));
        this.status = clamped === 1 ? null : clamped;
        if (this._bar) {
            var pct = (clamped * 100).toFixed(2) + '%';
            this._bar.style.width = pct;
            this._bar.setAttribute('aria-valuenow', String(Math.round(clamped * 100)));
        }
        return this;
    };
    NavigationProgress.prototype.inc = function (amount) {
        if (!this.options.enabled)
            return this;
        var current = this.status;
        if (current === null) {
            return this.start();
        }
        if (current >= 0.994) {
            return this;
        }
        var delta = amount;
        if (typeof delta !== 'number') {
            if (current >= 0 && current < 0.2)
                delta = 0.1;
            else if (current >= 0.2 && current < 0.5)
                delta = 0.04;
            else if (current >= 0.5 && current < 0.8)
                delta = 0.02;
            else if (current >= 0.8 && current < 0.99)
                delta = 0.005;
            else
                delta = 0;
        }
        var nextVal = Math.min(0.994, current + delta);
        return this.set(nextVal);
    };
    NavigationProgress.prototype.done = function (force) {
        var _this = this;
        if (force === void 0) { force = false; }
        if (!this.options.enabled || typeof document === 'undefined')
            return this;
        if (!this.isActive && !force && this.status === null)
            return this;
        this._clearTrickleAndWatchdog();
        this.set(1);
        this.isActive = false;
        var speed = this.options.speed;
        this._fadeTimer = setTimeout(function () {
            if (_this._container) {
                _this._container.style.opacity = '0';
                _this._container.classList.remove('melodi-progress-active');
            }
            _this._fadeTimer = setTimeout(function () {
                if (!_this.isActive && _this._bar) {
                    _this._bar.style.width = '0%';
                    _this._isErrorState = false;
                    if (_this._container) {
                        _this._container.classList.remove('melodi-progress-error');
                    }
                    _this._bar.style.backgroundColor = _this.options.color;
                }
            }, speed);
        }, Math.max(50, Math.round(speed * 0.6)));
        return this;
    };
    NavigationProgress.prototype.fail = function () {
        if (!this.options.enabled || typeof document === 'undefined')
            return this;
        this._ensureDOM();
        this._isErrorState = true;
        if (this._container) {
            this._container.classList.add('melodi-progress-error');
            this._container.style.opacity = '1';
        }
        if (this._bar) {
            this._bar.style.backgroundColor = this.options.errorColor;
        }
        return this.done(true);
    };
    NavigationProgress.prototype.destroy = function () {
        this._clearTimers();
        this.isActive = false;
        this.status = null;
        if (this._container && this._container.parentNode) {
            this._container.parentNode.removeChild(this._container);
        }
        this._container = null;
        this._bar = null;
        this._spinner = null;
    };
    NavigationProgress.prototype._clearTrickleAndWatchdog = function () {
        if (this._trickleTimer) {
            clearInterval(this._trickleTimer);
            this._trickleTimer = null;
        }
        if (this._watchdogTimer) {
            clearTimeout(this._watchdogTimer);
            this._watchdogTimer = null;
        }
    };
    NavigationProgress.prototype._clearTimers = function () {
        this._clearTrickleAndWatchdog();
        if (this._fadeTimer) {
            clearTimeout(this._fadeTimer);
            this._fadeTimer = null;
        }
    };
    NavigationProgress.prototype._ensureDOM = function () {
        if (typeof document === 'undefined' || !document.body)
            return;
        // Inject global keyframe/base styles once per document
        var styleId = 'melodi-router-progress-style';
        if (document.head && !document.getElementById(styleId)) {
            var styleEl = document.createElement('style');
            styleEl.id = styleId;
            styleEl.textContent = "\n.melodi-progress {\n    position: fixed;\n    top: 0;\n    left: 0;\n    right: 0;\n    pointer-events: none;\n    opacity: 0;\n}\n.melodi-progress-bar {\n    height: 100%;\n    width: 0%;\n    position: relative;\n}\n.melodi-progress-peg {\n    display: block;\n    position: absolute;\n    right: 0;\n    top: 0;\n    width: 80px;\n    height: 100%;\n    opacity: 1;\n    transform: rotate(3deg) translate(0px, -4px);\n}\n.melodi-progress-spinner {\n    display: block;\n    position: fixed;\n    top: 12px;\n    right: 12px;\n    width: 16px;\n    height: 16px;\n    box-sizing: border-box;\n    border: 2px solid transparent;\n    border-radius: 50%;\n    animation: melodi-progress-spin 400ms linear infinite;\n}\n@keyframes melodi-progress-spin {\n    0% { transform: rotate(0deg); }\n    100% { transform: rotate(360deg); }\n}";
            document.head.appendChild(styleEl);
        }
        if (!this._container || !this._container.parentNode) {
            var existing = document.querySelector('.melodi-progress');
            if (existing) {
                this._container = existing;
                this._bar = existing.querySelector('.melodi-progress-bar');
                this._spinner = existing.querySelector('.melodi-progress-spinner');
            }
            else {
                var container = document.createElement('div');
                container.className = 'melodi-progress';
                container.setAttribute('role', 'progressbar');
                container.setAttribute('aria-valuemin', '0');
                container.setAttribute('aria-valuemax', '100');
                var bar = document.createElement('div');
                bar.className = 'melodi-progress-bar';
                var peg = document.createElement('div');
                peg.className = 'melodi-progress-peg';
                bar.appendChild(peg);
                container.appendChild(bar);
                document.body.appendChild(container);
                this._container = container;
                this._bar = bar;
            }
        }
        this._applyStyles();
    };
    NavigationProgress.prototype._applyStyles = function () {
        if (!this._container || !this._bar)
            return;
        var heightStr = typeof this.options.height === 'number'
            ? "".concat(this.options.height, "px")
            : this.options.height;
        var speed = this.options.speed;
        var activeColor = this._isErrorState ? this.options.errorColor : this.options.color;
        this._container.className = ['melodi-progress', this.options.className, this.isActive ? 'melodi-progress-active' : '', this._isErrorState ? 'melodi-progress-error' : '']
            .filter(Boolean)
            .join(' ');
        this._container.style.height = heightStr;
        this._container.style.zIndex = String(this.options.zIndex);
        this._container.style.transition = "opacity ".concat(speed, "ms ease");
        this._bar.style.backgroundColor = activeColor;
        this._bar.style.boxShadow = "0 0 8px ".concat(activeColor);
        this._bar.style.transition = "width ".concat(speed, "ms cubic-bezier(0.4, 0, 0.2, 1), background-color ").concat(speed, "ms ease");
        var peg = this._bar.querySelector('.melodi-progress-peg');
        if (peg) {
            peg.style.boxShadow = "0 0 10px ".concat(activeColor, ", 0 0 5px ").concat(activeColor);
        }
        if (this.options.showSpinner) {
            if (!this._spinner) {
                var spinner = document.createElement('div');
                spinner.className = 'melodi-progress-spinner';
                this._container.appendChild(spinner);
                this._spinner = spinner;
            }
            this._spinner.style.borderTopColor = activeColor;
            this._spinner.style.borderLeftColor = activeColor;
            this._spinner.style.display = 'block';
        }
        else if (this._spinner) {
            if (this._spinner.parentNode) {
                this._spinner.parentNode.removeChild(this._spinner);
            }
            this._spinner = null;
        }
    };
    return NavigationProgress;
}());
export { NavigationProgress };
var MelodiRouter = /** @class */ (function () {
    function MelodiRouter(options) {
        this.beforeEachHook = null;
        this._afterEachHooks = [];
        this._eventListeners = {};
        this._navigationId = 0;
        this._activeNav = null;
        this._committedTargetKey = null;
        this._initialized = false;
        this._pendingMounts = [];
        this._resolvedComponents = new WeakMap();
        this._scrollPositions = new Map();
        this._popstateListener = null;
        this._hashchangeListener = null;
        this._ignoreNextHashChange = false;
        this.routes = options.routes || [];
        this.mode = options.mode || 'hash'; // Default to hash mode
        this.base = this._normalizeBase(options.base);
        this.progress = new NavigationProgress(options.progress);
        this.scrollBehavior = options.scrollBehavior !== undefined ? options.scrollBehavior : 'top';
        this.currentRoute = null;
        this.setRoute = null;
        this.params = null;
        this.setParams = null;
        this.query = null;
        this.setQuery = null;
        this.matched = null;
        this.setMatched = null;
    }
    MelodiRouter.prototype._normalizeBase = function (base) {
        if (!base)
            return '';
        var b = base.trim().replace(/\/+$/, '');
        if (!b)
            return '';
        return b.startsWith('/') ? b : '/' + b;
    };
    MelodiRouter.prototype.beforeEach = function (hook) {
        this.beforeEachHook = hook;
    };
    MelodiRouter.prototype.afterEach = function (hook) {
        var _this = this;
        if (typeof hook === 'function') {
            this._afterEachHooks.push(hook);
        }
        return function () {
            var idx = _this._afterEachHooks.indexOf(hook);
            if (idx !== -1)
                _this._afterEachHooks.splice(idx, 1);
        };
    };
    MelodiRouter.prototype.on = function (event, handler) {
        var _this = this;
        if (!event || typeof handler !== 'function')
            return function () { };
        this._eventListeners[event] = this._eventListeners[event] || [];
        this._eventListeners[event].push(handler);
        return function () { return _this.off(event, handler); };
    };
    MelodiRouter.prototype.off = function (event, handler) {
        var list = this._eventListeners[event];
        if (!list)
            return;
        var idx = list.indexOf(handler);
        if (idx !== -1)
            list.splice(idx, 1);
    };
    MelodiRouter.prototype._emit = function (event, payload) {
        var list = this._eventListeners[event];
        if (!list || list.length === 0)
            return;
        list.slice().forEach(function (fn) {
            try {
                fn(payload);
            }
            catch (err) {
                console.error("Error in router event listener (".concat(event, "):"), err);
            }
        });
    };
    MelodiRouter.prototype.install = function (app) {
        var _this = this;
        // Create reactive signals
        var _a = __read(app.reactivity.createSignal(this._getCurrentPath()), 2), readRoute = _a[0], writeRoute = _a[1];
        var _b = __read(app.reactivity.createSignal({}), 2), readParams = _b[0], writeParams = _b[1];
        var _c = __read(app.reactivity.createSignal({}), 2), readQuery = _c[0], writeQuery = _c[1];
        var _d = __read(app.reactivity.createSignal([]), 2), readMatched = _d[0], writeMatched = _d[1];
        this.currentRoute = readRoute;
        this.setRoute = writeRoute;
        this.params = readParams;
        this.setParams = writeParams;
        this.query = readQuery;
        this.setQuery = writeQuery;
        this.matched = readMatched;
        this.setMatched = writeMatched;
        // Listen to route changes based on mode
        if (this.mode === 'history') {
            this._popstateListener = function () {
                _this._handleRouteChange(undefined, false, 'pop');
            };
            window.addEventListener('popstate', this._popstateListener);
        }
        else {
            this._hashchangeListener = function () {
                if (_this._ignoreNextHashChange) {
                    _this._ignoreNextHashChange = false;
                    return;
                }
                _this._handleRouteChange(undefined, false, 'pop');
            };
            window.addEventListener('hashchange', this._hashchangeListener);
        }
        // Initial route resolution
        this._handleRouteChange(undefined, true, 'replace');
        // Register global components
        app.components['router-link'] = this._createRouterLink();
        app.components['router-view'] = this._createRouterView(app);
        // Expose router on app and make it available in components via $router
        app.router = this;
        // Add $router to component instances
        var originalMount = app.mount.bind(app);
        app.mount = function (target) {
            var result = originalMount(target);
            // Access root component and add $router
            var root = (typeof target === 'string' ? document.querySelector(target) : target);
            if (root && root.__melodijs_root) {
                var comp = root.__melodijs_root;
                if (comp.state) {
                    comp.state.$router = app.router;
                }
            }
            return result;
        };
    };
    MelodiRouter.prototype.destroy = function () {
        if (typeof window !== 'undefined') {
            if (this._popstateListener) {
                window.removeEventListener('popstate', this._popstateListener);
                this._popstateListener = null;
            }
            if (this._hashchangeListener) {
                window.removeEventListener('hashchange', this._hashchangeListener);
                this._hashchangeListener = null;
            }
        }
        this.progress.destroy();
        this._eventListeners = {};
        this._afterEachHooks = [];
    };
    MelodiRouter.prototype._getCurrentPath = function () {
        if (this.mode === 'history') {
            var pathname = (typeof window !== 'undefined' && window.location && window.location.pathname) || '/';
            if (this.base) {
                if (pathname === this.base) {
                    return '/';
                }
                if (pathname.startsWith(this.base + '/')) {
                    var sliced = pathname.slice(this.base.length);
                    return sliced.startsWith('/') ? sliced : '/' + sliced;
                }
            }
            return pathname || '/';
        }
        var hash = window.location.hash.slice(1);
        return hash.split('?')[0] || '/';
    };
    MelodiRouter.prototype._getCurrentQueryString = function () {
        if (this.mode === 'history') {
            return window.location.search.slice(1);
        }
        var hash = window.location.hash.slice(1);
        return hash.split('?')[1] || '';
    };
    MelodiRouter.prototype._getCurrentQuery = function (explicitQueryString) {
        var queryString = explicitQueryString !== undefined ? explicitQueryString : this._getCurrentQueryString();
        if (!queryString)
            return {};
        var query = {};
        queryString.split('&').forEach(function (pair) {
            var _a = __read(pair.split('='), 2), key = _a[0], value = _a[1];
            if (key)
                query[decodeURIComponent(key)] = decodeURIComponent(value || '');
        });
        return query;
    };
    MelodiRouter.prototype._parseTarget = function (rawTarget) {
        if (typeof rawTarget === 'string') {
            var clean = rawTarget.startsWith('#') ? rawTarget.slice(1) : rawTarget;
            var _a = __read(clean.split('?'), 2), rawPath = _a[0], rawQuery = _a[1];
            var path_1 = rawPath ? (rawPath.startsWith('/') ? rawPath : '/' + rawPath) : '/';
            var queryString_1 = rawQuery || '';
            var rawUrl_1 = queryString_1 ? "".concat(path_1, "?").concat(queryString_1) : path_1;
            return { path: path_1, queryString: queryString_1, targetKey: "".concat(path_1, "?").concat(queryString_1), rawUrl: rawUrl_1 };
        }
        var path = this._getCurrentPath();
        var queryString = this._getCurrentQueryString();
        var rawUrl = queryString ? "".concat(path, "?").concat(queryString) : path;
        return { path: path, queryString: queryString, targetKey: "".concat(path, "?").concat(queryString), rawUrl: rawUrl };
    };
    MelodiRouter.prototype.push = function (path) {
        var normalized = path.startsWith('/') || path.startsWith('#') ? path : '/' + path;
        var cleanTarget = normalized.startsWith('#') ? normalized.slice(1) : normalized;
        this._handleRouteChange(cleanTarget, false, 'push');
    };
    MelodiRouter.prototype.replace = function (path) {
        var normalized = path.startsWith('/') || path.startsWith('#') ? path : '/' + path;
        var cleanTarget = normalized.startsWith('#') ? normalized.slice(1) : normalized;
        this._handleRouteChange(cleanTarget, false, 'replace');
    };
    MelodiRouter.prototype._commitBrowserUrl = function (rawUrl, historyAction) {
        if (historyAction === 'pop' || typeof window === 'undefined')
            return;
        if (this.mode === 'history') {
            var targetPath = rawUrl.startsWith('/') ? rawUrl : '/' + rawUrl;
            var fullUrl = (this.base || '') + targetPath;
            if (historyAction === 'replace') {
                window.history.replaceState({}, '', fullUrl);
            }
            else {
                window.history.pushState({}, '', fullUrl);
            }
        }
        else {
            var targetHash = '#' + (rawUrl.startsWith('/') ? rawUrl : '/' + rawUrl);
            if (window.location.hash !== targetHash) {
                if (window.history && typeof window.history.pushState === 'function') {
                    if (historyAction === 'replace') {
                        window.history.replaceState({}, '', targetHash);
                    }
                    else {
                        window.history.pushState({}, '', targetHash);
                    }
                }
                else {
                    this._ignoreNextHashChange = true;
                    window.location.hash = targetHash;
                }
            }
        }
    };
    MelodiRouter.prototype.back = function () {
        window.history.back();
    };
    MelodiRouter.prototype.forward = function () {
        window.history.forward();
    };
    MelodiRouter.prototype.go = function (delta) {
        window.history.go(delta);
    };
    MelodiRouter.prototype._registerPendingMount = function (promise) {
        this._pendingMounts.push(promise);
    };
    MelodiRouter.prototype._waitForPendingMounts = function () {
        return __awaiter(this, void 0, void 0, function () {
            var safety, batch;
            return __generator(this, function (_a) {
                switch (_a.label) {
                    case 0:
                        safety = 0;
                        _a.label = 1;
                    case 1:
                        if (!(this._pendingMounts.length > 0 && safety < 20)) return [3 /*break*/, 3];
                        batch = this._pendingMounts.slice();
                        this._pendingMounts = [];
                        return [4 /*yield*/, Promise.all(batch)];
                    case 2:
                        _a.sent();
                        safety++;
                        return [3 /*break*/, 1];
                    case 3: return [2 /*return*/];
                }
            });
        });
    };
    MelodiRouter.prototype._isAsyncLoader = function (comp) {
        return typeof comp === 'function' && !comp.template && !comp.data;
    };
    MelodiRouter.prototype._resolveRouteComponents = function (routes) {
        return __awaiter(this, void 0, void 0, function () {
            var routes_1, routes_1_1, route, loaded, resolved, e_1_1;
            var e_1, _a;
            return __generator(this, function (_b) {
                switch (_b.label) {
                    case 0:
                        _b.trys.push([0, 5, 6, 7]);
                        routes_1 = __values(routes), routes_1_1 = routes_1.next();
                        _b.label = 1;
                    case 1:
                        if (!!routes_1_1.done) return [3 /*break*/, 4];
                        route = routes_1_1.value;
                        if (!(route && this._isAsyncLoader(route.component))) return [3 /*break*/, 3];
                        if (!!this._resolvedComponents.has(route.component)) return [3 /*break*/, 3];
                        return [4 /*yield*/, route.component()];
                    case 2:
                        loaded = _b.sent();
                        resolved = (loaded && loaded.default) ? loaded.default : loaded;
                        this._resolvedComponents.set(route.component, resolved);
                        _b.label = 3;
                    case 3:
                        routes_1_1 = routes_1.next();
                        return [3 /*break*/, 1];
                    case 4: return [3 /*break*/, 7];
                    case 5:
                        e_1_1 = _b.sent();
                        e_1 = { error: e_1_1 };
                        return [3 /*break*/, 7];
                    case 6:
                        try {
                            if (routes_1_1 && !routes_1_1.done && (_a = routes_1.return)) _a.call(routes_1);
                        }
                        finally { if (e_1) throw e_1.error; }
                        return [7 /*endfinally*/];
                    case 7: return [2 /*return*/];
                }
            });
        });
    };
    MelodiRouter.prototype._getResolvedComponent = function (route) {
        if (this._isAsyncLoader(route.component)) {
            return this._resolvedComponents.get(route.component) || { template: '' };
        }
        return route.component;
    };
    MelodiRouter.prototype._handleRouteChange = function (explicitTarget, isInitial, historyAction) {
        var _this = this;
        if (isInitial === void 0) { isInitial = false; }
        if (historyAction === void 0) { historyAction = 'push'; }
        var _a = this._parseTarget(explicitTarget), newPath = _a.path, queryString = _a.queryString, targetKey = _a.targetKey, rawUrl = _a.rawUrl;
        var oldPath = this._initialized && this.currentRoute ? this.currentRoute() : null;
        // Deduplicate browser hashchange/popstate event when push/replace already started this exact navigation
        if (!isInitial && this._activeNav && this._activeNav.targetKey === targetKey) {
            return;
        }
        // Ignore redundant navigation if already on the exact same route and query
        if (!isInitial && !this._activeNav && this._initialized && this._committedTargetKey === targetKey) {
            return;
        }
        // Save current scroll position for the route we are leaving (before anything changes)
        if (!isInitial &&
            oldPath &&
            typeof window !== 'undefined' &&
            typeof window.scrollY === 'number') {
            this._scrollPositions.set(oldPath, {
                top: window.scrollY || 0,
                left: window.scrollX || 0
            });
        }
        // Cancel any in-flight older navigation
        if (this._activeNav) {
            var prev = this._activeNav;
            this._activeNav = null;
            this._emit('navigation:cancelled', {
                to: prev.to,
                from: prev.from,
                navigationId: prev.id,
                reason: 'superseded'
            });
        }
        var navId = ++this._navigationId;
        this._activeNav = { id: navId, to: newPath, from: oldPath, targetKey: targetKey };
        // Start progress bar and emit navigation:start
        if (!isInitial) {
            this.progress.start();
        }
        this._emit('navigation:start', {
            to: newPath,
            from: oldPath,
            navigationId: navId
        });
        var nextCalled = false;
        var next = function (redirectPathOrAction) {
            if (nextCalled)
                return;
            nextCalled = true;
            // Ignore if a newer navigation has started
            if (!_this._activeNav || _this._activeNav.id !== navId) {
                return;
            }
            // Explicit cancellation: next(false)
            if (redirectPathOrAction === false) {
                _this._activeNav = null;
                _this.progress.done();
                _this._emit('navigation:cancelled', {
                    to: newPath,
                    from: oldPath,
                    navigationId: navId,
                    reason: 'guard'
                });
                return;
            }
            // Redirection: next('/other')
            if (typeof redirectPathOrAction === 'string' && redirectPathOrAction.length > 0) {
                _this.push(redirectPathOrAction);
                return;
            }
            // Proceed with navigation and component resolution
            _this._commitNavigation(navId, newPath, oldPath, queryString, targetKey, rawUrl, isInitial, historyAction);
        };
        if (this.beforeEachHook) {
            try {
                var guardResult = this.beforeEachHook(newPath, oldPath || '', next);
                if (guardResult && typeof guardResult.then === 'function') {
                    guardResult.catch(function (err) {
                        _this._handleNavigationError(navId, newPath, oldPath, err);
                    });
                }
            }
            catch (err) {
                this._handleNavigationError(navId, newPath, oldPath, err);
            }
        }
        else {
            next();
        }
    };
    MelodiRouter.prototype._applyScroll = function (to, from, historyAction) {
        var _a, _b, _c, _d, _e, _f;
        if (this.scrollBehavior === false)
            return;
        if (typeof window === 'undefined' ||
            typeof window.scrollTo !== 'function' ||
            (window.navigator && /jsdom/i.test(window.navigator.userAgent || ''))) {
            return;
        }
        var savedPosition = historyAction === 'pop' ? (this._scrollPositions.get(to) || null) : null;
        if (typeof this.scrollBehavior === 'function') {
            var pos = this.scrollBehavior(to, from, savedPosition);
            if (pos && typeof pos === 'object') {
                try {
                    window.scrollTo({
                        top: (_a = pos.top) !== null && _a !== void 0 ? _a : 0,
                        left: (_b = pos.left) !== null && _b !== void 0 ? _b : 0,
                        behavior: pos.behavior || 'instant'
                    });
                }
                catch (e) {
                    try {
                        window.scrollTo((_c = pos.left) !== null && _c !== void 0 ? _c : 0, (_d = pos.top) !== null && _d !== void 0 ? _d : 0);
                    }
                    catch (err) { }
                }
            }
            return;
        }
        var targetPos = savedPosition || { top: 0, left: 0 };
        try {
            window.scrollTo((_e = targetPos.left) !== null && _e !== void 0 ? _e : 0, (_f = targetPos.top) !== null && _f !== void 0 ? _f : 0);
        }
        catch (e) { }
    };
    MelodiRouter.prototype._commitNavigation = function (navId, newPath, oldPath, queryString, targetKey, rawUrl, isInitial, historyAction) {
        return __awaiter(this, void 0, void 0, function () {
            var _a, matched, params, err_1;
            return __generator(this, function (_b) {
                switch (_b.label) {
                    case 0:
                        _b.trys.push([0, 3, , 4]);
                        _a = this._matchRoute(newPath), matched = _a.matched, params = _a.params;
                        // Resolve any async route components before updating views or URL
                        return [4 /*yield*/, this._resolveRouteComponents(matched)];
                    case 1:
                        // Resolve any async route components before updating views or URL
                        _b.sent();
                        // Verify this navigation is still the active one after async resolution
                        if (!this._activeNav || this._activeNav.id !== navId) {
                            return [2 /*return*/];
                        }
                        // Commit browser URL now that guard and async components have resolved
                        if (!isInitial) {
                            this._commitBrowserUrl(rawUrl, historyAction);
                        }
                        this._pendingMounts = [];
                        // Update reactive signals (triggers <router-view> effects synchronously)
                        this.setRoute(newPath);
                        this.setMatched(matched);
                        this.setParams(params || {});
                        this.setQuery(this._getCurrentQuery(queryString));
                        this._initialized = true;
                        this._committedTargetKey = targetKey;
                        // Wait for all mounted <router-view> components (and nested views / async templates) to finish rendering
                        return [4 /*yield*/, this._waitForPendingMounts()];
                    case 2:
                        // Wait for all mounted <router-view> components (and nested views / async templates) to finish rendering
                        _b.sent();
                        // Verify again that no newer navigation superseded this one during mount
                        if (!this._activeNav || this._activeNav.id !== navId) {
                            return [2 /*return*/];
                        }
                        // Scroll to top (or restore saved position) ONLY after the new view is mounted in the DOM
                        if (!isInitial) {
                            this._applyScroll(newPath, oldPath, historyAction);
                        }
                        this._activeNav = null;
                        if (!isInitial) {
                            this.progress.done();
                        }
                        this._emit('navigation:complete', {
                            to: newPath,
                            from: oldPath,
                            navigationId: navId
                        });
                        this._afterEachHooks.slice().forEach(function (hook) {
                            try {
                                hook(newPath, oldPath);
                            }
                            catch (err) {
                                console.error('Error in router afterEach hook:', err);
                            }
                        });
                        return [3 /*break*/, 4];
                    case 3:
                        err_1 = _b.sent();
                        this._handleNavigationError(navId, newPath, oldPath, err_1);
                        return [3 /*break*/, 4];
                    case 4: return [2 /*return*/];
                }
            });
        });
    };
    MelodiRouter.prototype._handleNavigationError = function (navId, to, from, error) {
        if (!this._activeNav || this._activeNav.id !== navId) {
            return;
        }
        this._activeNav = null;
        this.progress.fail();
        this._emit('navigation:error', {
            to: to,
            from: from,
            navigationId: navId,
            error: error
        });
    };
    MelodiRouter.prototype._matchRoute = function (path) {
        var _this = this;
        var matched = [];
        var params = {};
        var findMatch = function (routes, currentPath, parentPath) {
            var e_2, _a;
            if (parentPath === void 0) { parentPath = ''; }
            try {
                for (var routes_2 = __values(routes), routes_2_1 = routes_2.next(); !routes_2_1.done; routes_2_1 = routes_2.next()) {
                    var route = routes_2_1.value;
                    // Construct full path for this route
                    var fullPath = (parentPath + '/' + route.path).replace(/\/+/g, '/');
                    if (fullPath !== '/' && fullPath.endsWith('/'))
                        fullPath = fullPath.slice(0, -1);
                    // Check if this route matches the beginning of the current path
                    var routeParams = _this._extractParams(fullPath, currentPath, !!route.children);
                    if (routeParams !== null) {
                        matched.push(route);
                        params = __assign(__assign({}, params), routeParams);
                        if (route.children) {
                            // Continue matching children
                            if (findMatch(route.children, currentPath, fullPath)) {
                                return true;
                            }
                            else {
                                if (!route.children && fullPath === currentPath) {
                                    return true;
                                }
                                // If it has children but no child matched, and it's not an exact match for itself, backtrack
                                matched.pop();
                                for (var key in routeParams) {
                                    delete params[key];
                                }
                                continue; // Try next sibling route
                            }
                        }
                        return true;
                    }
                }
            }
            catch (e_2_1) { e_2 = { error: e_2_1 }; }
            finally {
                try {
                    if (routes_2_1 && !routes_2_1.done && (_a = routes_2.return)) _a.call(routes_2);
                }
                finally { if (e_2) throw e_2.error; }
            }
            return false;
        };
        findMatch(this.routes, path);
        return { matched: matched, params: params };
    };
    MelodiRouter.prototype._extractParams = function (pattern, path, partial) {
        if (partial === void 0) { partial = false; }
        var patternParts = pattern.split('/').filter(function (p) { return p; });
        var pathParts = path.split('/').filter(function (p) { return p; });
        if (!partial && patternParts.length !== pathParts.length) {
            return null;
        }
        if (partial && pathParts.length < patternParts.length) {
            return null;
        }
        var params = {};
        for (var i = 0; i < patternParts.length; i++) {
            var patternPart = patternParts[i];
            var pathPart = pathParts[i];
            if (patternPart === '*') {
                params['pathMatch'] = '/' + pathParts.slice(i).join('/');
                return params;
            }
            if (patternPart.startsWith(':')) {
                var paramName = patternPart.slice(1);
                if (pathPart === undefined)
                    return null;
                params[paramName] = pathPart;
            }
            else if (patternPart !== pathPart) {
                return null;
            }
        }
        if (partial && patternParts.length < pathParts.length) {
            var matchedPathSegment = pathParts.slice(0, patternParts.length).join('/');
            var fullPathSegment = patternParts.map(function (p, i) { return p.startsWith(':') ? pathParts[i] : p; }).join('/');
            if (matchedPathSegment !== fullPathSegment) {
                return null;
            }
        }
        else if (!partial && patternParts.length !== pathParts.length) {
            return null;
        }
        return params;
    };
    MelodiRouter.prototype._createRouterLink = function () {
        var router = this;
        return {
            props: ['to'],
            template: '<a :href="href" @click="navigate"><slot></slot></a>',
            computed: {
                href: function () {
                    if (router.mode === 'history') {
                        var rawTo = this.to || '';
                        var toPath = rawTo.startsWith('/') ? rawTo : '/' + rawTo;
                        return (router.base || '') + toPath;
                    }
                    return '#' + this.to;
                }
            },
            methods: {
                navigate: function (e) {
                    e.preventDefault();
                    router.push(this.to);
                }
            }
        };
    };
    MelodiRouter.prototype._createRouterView = function (app) {
        var router = this;
        return {
            template: '<div class="router-view-container"></div>',
            hooks: {
                mounted: function () {
                    var state = this;
                    var el = state.__lastEl;
                    if (!el) {
                        console.error('router-view: Could not find element');
                        return;
                    }
                    var container = el.querySelector('.router-view-container');
                    if (!container) {
                        console.error('router-view: Could not find container');
                        return;
                    }
                    // Determine depth
                    var depth = 0;
                    var p = el.parentElement;
                    while (p) {
                        if (p.classList.contains('router-view-container')) {
                            depth++;
                        }
                        p = p.parentElement;
                    }
                    var currentComponent = null;
                    var currentWrapper = null;
                    // Create an effect that runs whenever matched routes change
                    app.reactivity.createEffect(function () {
                        var matched = router.matched();
                        var route = matched[depth];
                        var transitionName = route ? route.transition : null;
                        // Function to mount new component and register its completion promise
                        var mountNew = function (wrapper) {
                            if (route) {
                                try {
                                    var compDef = router._getResolvedComponent(route);
                                    var comp = new Component(compDef);
                                    var mountPromise = comp.mount(wrapper, app);
                                    router._registerPendingMount(mountPromise);
                                    return comp;
                                }
                                catch (e) {
                                    console.error('Error mounting route component:', e);
                                    wrapper.innerHTML = '<div>Error loading component</div>';
                                    router._registerPendingMount(Promise.reject(e));
                                    return null;
                                }
                            }
                            return null;
                        };
                        var raf = (typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function')
                            ? window.requestAnimationFrame.bind(window)
                            : function (cb) { return setTimeout(cb, 16); };
                        if (transitionName) {
                            // --- Transition Logic ---
                            // 1. Handle old component (Leave) FIRST by freezing its exact viewport position
                            // so that resetting window scroll for the new page never causes the old page to jump upward
                            if (currentWrapper) {
                                var oldWrapper_1 = currentWrapper;
                                var oldComp_1 = currentComponent;
                                try {
                                    var rect = oldWrapper_1.getBoundingClientRect();
                                    if (rect && rect.width > 0) {
                                        oldWrapper_1.style.position = 'fixed';
                                        oldWrapper_1.style.top = "".concat(rect.top, "px");
                                        oldWrapper_1.style.left = "".concat(rect.left, "px");
                                        oldWrapper_1.style.width = "".concat(rect.width, "px");
                                        oldWrapper_1.style.pointerEvents = 'none';
                                        oldWrapper_1.style.zIndex = '1';
                                    }
                                }
                                catch (e) { }
                                oldWrapper_1.classList.add("".concat(transitionName, "-leave-from"));
                                oldWrapper_1.classList.add("".concat(transitionName, "-leave-active"));
                                // Force reflow
                                void oldWrapper_1.offsetWidth;
                                // Next frame
                                raf(function () {
                                    oldWrapper_1.classList.remove("".concat(transitionName, "-leave-from"));
                                    oldWrapper_1.classList.add("".concat(transitionName, "-leave-to"));
                                });
                                // Cleanup after transition
                                var onTransitionEnd = function () {
                                    if (oldWrapper_1.parentNode === container) {
                                        container.removeChild(oldWrapper_1);
                                    }
                                    if (oldComp_1) {
                                        try {
                                            oldComp_1.unmount();
                                        }
                                        catch (e) { }
                                    }
                                };
                                setTimeout(onTransitionEnd, 500);
                                oldWrapper_1.addEventListener('transitionend', onTransitionEnd, { once: true });
                            }
                            // 2. Prepare and mount new component
                            var newWrapper_1 = document.createElement('div');
                            newWrapper_1.className = "route-wrapper";
                            newWrapper_1.classList.add("".concat(transitionName, "-enter-from"));
                            newWrapper_1.classList.add("".concat(transitionName, "-enter-active"));
                            container.appendChild(newWrapper_1);
                            var newComp = mountNew(newWrapper_1);
                            // 3. Handle new component (Enter)
                            void newWrapper_1.offsetWidth;
                            raf(function () {
                                newWrapper_1.classList.remove("".concat(transitionName, "-enter-from"));
                                newWrapper_1.classList.add("".concat(transitionName, "-enter-to"));
                                var onEnterEnd = function () {
                                    newWrapper_1.classList.remove("".concat(transitionName, "-enter-active"));
                                    newWrapper_1.classList.remove("".concat(transitionName, "-enter-to"));
                                };
                                setTimeout(onEnterEnd, 500);
                                newWrapper_1.addEventListener('transitionend', onEnterEnd, { once: true });
                            });
                            currentComponent = newComp;
                            currentWrapper = newWrapper_1;
                        }
                        else {
                            // --- No Transition (Instant) ---
                            container.innerHTML = '';
                            if (currentComponent) {
                                try {
                                    currentComponent.unmount();
                                }
                                catch (e) {
                                    console.error('Error unmounting component:', e);
                                }
                                currentComponent = null;
                            }
                            currentWrapper = null;
                            if (route) {
                                var wrapper = document.createElement('div');
                                wrapper.className = 'route-wrapper';
                                container.appendChild(wrapper);
                                currentComponent = mountNew(wrapper);
                                currentWrapper = wrapper;
                            }
                        }
                    });
                }
            }
        };
    };
    return MelodiRouter;
}());
export { MelodiRouter };
