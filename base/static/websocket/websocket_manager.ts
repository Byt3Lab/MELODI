// @ts-nocheck
/**
 * WebSocketManager handles the communication between the client and the MELODI backend.
 * It supports a request-response pattern (RPC), event-based notifications,
 * and a 3-minute grace period to prevent flickering during page reloads/navigations.
 */
class WebSocketManager {
    constructor() {
        this.socket = null;
        this.url = null;
        this._pendingCalls = new Map(); // id -> {resolve, reject, timeout}
        this._listeners = new Map();    // eventType -> Set of callbacks
        this._reconnectAttempts = 0;
        this._maxReconnectDelay = 10000;
        this._rpcTimeout = 30000;       // 30 seconds
        this.gracePeriodMs = 180000;    // 3 minutes grace period (180s)
        this._graceTimer = null;
        this.status = "connecting";     // 'connected' | 'reconnecting' | 'disconnected'
        this.subscribedChannels = new Set();

        // Persistent Session ID per browser tab/session
        this.sessionId = this._getOrCreateSessionId();

        // Detect page reloads and link navigations to suppress disconnect flashes
        if (typeof window !== "undefined") {
            const handleUnload = () => {
                try {
                    sessionStorage.setItem("melodi_ws_unloading", "true");
                    sessionStorage.setItem("melodi_ws_last_active", Date.now().toString());
                } catch (e) {}
            };
            window.addEventListener("beforeunload", handleUnload);
            window.addEventListener("pagehide", handleUnload);

            // Check if we are resuming an active session within the 3-minute grace window
            const lastActive = this._getLastActiveTimestamp();
            if (lastActive && (Date.now() - lastActive < this.gracePeriodMs)) {
                this.status = "reconnecting";
            }
        }
    }

    _getOrCreateSessionId() {
        try {
            let sid = sessionStorage.getItem("melodi_ws_session_id");
            if (!sid) {
                sid = "sess_" + this._generateId();
                sessionStorage.setItem("melodi_ws_session_id", sid);
            }
            return sid;
        } catch (e) {
            return "sess_" + this._generateId();
        }
    }

    _getLastActiveTimestamp() {
        try {
            const t = sessionStorage.getItem("melodi_ws_last_active");
            return t ? parseInt(t, 10) : null;
        } catch (e) {
            return null;
        }
    }

    isInGracePeriod() {
        const lastActive = this._getLastActiveTimestamp();
        if (!lastActive) return false;
        return (Date.now() - lastActive) < this.gracePeriodMs;
    }

    /**
     * Connect to the WebSocket server.
     * @param {string} url - The WebSocket URL (default: /ws)
     */
    connect(url = "/ws") {
        if (this.socket && (this.socket.readyState === WebSocket.CONNECTING || this.socket.readyState === WebSocket.OPEN)) {
            return;
        }

        // Handle relative URLs (connect to melodi_websocket service)
        if (!url.startsWith("ws://") && !url.startsWith("wss://")) {
            if (window.MELODI_WEBSOCKET_URL) {
                url = window.MELODI_WEBSOCKET_URL;
            } else {
                const isHttps = window.location.protocol === "https:";
                const protocol = isHttps ? "wss://" : "ws://";
                const hostPort = window.location.port;

                let portStr = "";
                if (window.MELODI_WEBSOCKET_PORT) {
                    portStr = `:${window.MELODI_WEBSOCKET_PORT}`;
                } else if (hostPort && hostPort !== "80" && hostPort !== "443") {
                    // In dev mode (e.g. localhost:3000), target websocket sidecar at running_port + 2
                    portStr = `:${parseInt(hostPort) + 2}`;
                }
                // In production (empty port, 80, 443, or HTTPS reverse proxy), connect to reverse-proxied /ws path without custom port

                url = `${protocol}${window.location.hostname}${portStr}${url}`;
            }
        }

        // Attach session_id query param for session continuity
        const separator = url.includes("?") ? "&" : "?";
        if (!url.includes("session_id=")) {
            url = `${url}${separator}session_id=${encodeURIComponent(this.sessionId)}`;
        }

        this.url = url;
        console.log(`[WS] Connecting to ${url}... (session: ${this.sessionId})`);
        this.socket = new WebSocket(url);

        this.socket.onopen = () => {
            console.log("[WS] Connection established.");
            this._reconnectAttempts = 0;
            this.status = "connected";

            try {
                sessionStorage.removeItem("melodi_ws_unloading");
                sessionStorage.setItem("melodi_ws_last_active", Date.now().toString());
            } catch (e) {}

            if (this._graceTimer) {
                clearTimeout(this._graceTimer);
                this._graceTimer = null;
            }

            this._emit("open", null);
            this._emit("status_change", { status: "connected", sessionId: this.sessionId });

            // Automatically resubscribe to all active channels
            for (const ch of this.subscribedChannels) {
                try {
                    this.socket.send(JSON.stringify({ action: "subscribe", channel: ch }));
                    console.log(`[WS] Resubscribed to channel '${ch}'`);
                } catch (e) {}
            }
        };

        this.socket.onmessage = (event) => {
            try {
                sessionStorage.setItem("melodi_ws_last_active", Date.now().toString());
            } catch (e) {}
            this._handleMessage(event.data);
        };

        this.socket.onclose = (event) => {
            console.log(`[WS] Connection closed (code: ${event.code}).`);
            this.socket = null;

            let isUnloading = false;
            try {
                isUnloading = sessionStorage.getItem("melodi_ws_unloading") === "true";
            } catch (e) {}

            const lastActive = this._getLastActiveTimestamp() || Date.now();
            const elapsed = Date.now() - lastActive;
            const remaining = Math.max(0, this.gracePeriodMs - elapsed);

            if (isUnloading || remaining > 0) {
                // Inside 3-minute grace period
                this.status = "reconnecting";
                this._emit("status_change", {
                    status: "reconnecting",
                    inGracePeriod: true,
                    remainingMs: remaining,
                    code: event.code
                });

                if (!this._graceTimer) {
                    this._graceTimer = setTimeout(() => {
                        this.status = "disconnected";
                        this._graceTimer = null;
                        console.warn("[WS] 3-minute grace period expired. User is permanently disconnected.");
                        this._emit("status_change", { status: "disconnected", inGracePeriod: false });
                        this._emit("close", event);
                    }, remaining);
                }
            } else {
                // Permanently disconnected
                this.status = "disconnected";
                this._emit("status_change", { status: "disconnected", inGracePeriod: false });
                this._emit("close", event);
            }

            this._scheduleReconnect();
        };

        this.socket.onerror = (error) => {
            console.error("[WS] Error:", error);
            this._emit("error", error);
        };
    }

    /**
     * Call a registered module function on the backend.
     * @param {string} module - Module name.
     * @param {string} functionName - Function name in the module.
     * @param {object} params - Parameters object.
     * @returns {Promise<any>}
     */
    async call(module, functionName, params = {}) {
        if (!this.socket || this.socket.readyState !== WebSocket.OPEN) {
            throw new Error("WebSocket is not connected.");
        }

        const id = this._generateId();
        const payload = { id, module, function: functionName, params };

        return new Promise((resolve, reject) => {
            const timeout = setTimeout(() => {
                if (this._pendingCalls.has(id)) {
                    this._pendingCalls.delete(id);
                    reject(new Error(`RPC Timeout: ${module}.${functionName} (${id})`));
                }
            }, this._rpcTimeout);

            this._pendingCalls.set(id, { resolve, reject, timeout });
            this.socket.send(JSON.stringify(payload));
        });
    }

    /**
     * Add an event listener for WebSocket events or broadcasted messages.
     * @param {string} type - Event type ('open', 'close', 'error', or custom)
     * @param {Function} callback 
     */
    on(type, callback) {
        if (!this._listeners.has(type)) {
            this._listeners.set(type, new Set());
        }
        this._listeners.get(type).add(callback);
    }

    /**
     * Remove an event listener.
     */
    off(type, callback) {
        if (this._listeners.has(type)) {
            this._listeners.get(type).delete(callback);
        }
    }

    /**
     * Subscribe to a pub/sub channel on melodi_websocket.
     * @param {string} channel
     */
    subscribe(channel) {
        if (!channel) return;
        this.subscribedChannels.add(channel);
        if (this.socket && this.socket.readyState === WebSocket.OPEN) {
            try {
                this.socket.send(JSON.stringify({ action: "subscribe", channel }));
                console.log(`[WS] Subscribed to '${channel}'`);
            } catch (e) {
                console.warn(`[WS] Failed to send subscribe for '${channel}':`, e);
            }
        }
    }

    /**
     * Unsubscribe from a pub/sub channel.
     * @param {string} channel
     */
    unsubscribe(channel) {
        if (!channel) return;
        this.subscribedChannels.delete(channel);
        if (this.socket && this.socket.readyState === WebSocket.OPEN) {
            try {
                this.socket.send(JSON.stringify({ action: "unsubscribe", channel }));
                console.log(`[WS] Unsubscribed from '${channel}'`);
            } catch (e) {}
        }
    }

    /**
     * Send a raw action payload over WebSocket.
     */
    send(action, params = {}) {
        if (this.socket && this.socket.readyState === WebSocket.OPEN) {
            try {
                this.socket.send(JSON.stringify({ action, ...params }));
            } catch (e) {
                console.warn(`[WS] Failed to send action '${action}':`, e);
            }
        }
    }

    /**
     * Disconnect the WebSocket.
     */
    disconnect() {
        if (this.socket) {
            this.socket.onclose = null; // Prevent auto-reconnect
            this.socket.close();
            this.socket = null;
        }
    }

    // --- Private Methods ---

    _handleMessage(data) {
        try {
            const message = JSON.parse(data);

            // 1. Check if it's an RPC response
            if (message.id && this._pendingCalls.has(message.id)) {
                const { resolve, reject, timeout } = this._pendingCalls.get(message.id);
                clearTimeout(timeout);
                this._pendingCalls.delete(message.id);
                
                if (message.status === "ok") {
                    resolve(message.result);
                } else {
                    reject(new Error(message.error || "Unknown RPC error"));
                }
                return;
            }

            // 2. Otherwise, treat as a generic event/broadcast
            this._emit("message", message);
            if (message.type) {
                this._emit(message.type, message.data || message);
            }
            if (message.event) {
                this._emit(message.event, message.data || message);
            }

        } catch (e) {
            console.warn("[WS] Failed to parse message:", data, e);
        }
    }

    _emit(type, data) {
        const callbacks = this._listeners.get(type);
        if (callbacks) {
            callbacks.forEach(cb => {
                try {
                    cb(data);
                } catch (e) {
                    console.error(`[WS] Error in listener '${type}':`, e);
                }
            });
        }
    }

    _scheduleReconnect() {
        const delay = Math.min(1000 * Math.pow(2, this._reconnectAttempts), this._maxReconnectDelay);
        this._reconnectAttempts++;
        console.log(`[WS] Reconnecting in ${delay}ms...`);
        setTimeout(() => this.connect(this.url), delay);
    }

    _generateId() {
        return Math.random().toString(36).substring(2, 15) +
            Math.random().toString(36).substring(2, 15);
    }
}

// Global instance for convenience
window.wsManager = new WebSocketManager();
window.WebSocketManager = WebSocketManager;