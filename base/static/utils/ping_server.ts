// @ts-nocheck
class PingSever {
    constructor(options = {}) {
        this.desable_page = options.desable_page !== undefined ? options.desable_page : true;
        this.await_connexion = options.await_connexion !== undefined ? options.await_connexion : true;
        this.max_ping = options.max_ping || 30;
        this.interval = options.interval || 1000;
        this.initial_boot_id = options.initial_boot_id || null;
        this.initial_boot_ts = options.initial_boot_ts !== undefined && options.initial_boot_ts !== null ? Number(options.initial_boot_ts) : null;
        this.message = options.message || "Opération en cours. Redémarrage de Melodi, veuillez patienter...";
    }

    async ping(callbackSuccess, callbackError) {
        if (this.desable_page) {
            this._desable_page(this.message);
        }
        await this.do_fetch(callbackSuccess, callbackError);
    }

    _isNewBoot(data) {
        if (this.initial_boot_ts !== null && !Number.isNaN(this.initial_boot_ts)) {
            return !!(data && typeof data.boot_ts === "number" && data.boot_ts > this.initial_boot_ts);
        }
        if (this.initial_boot_id) {
            return !!(data && data.boot_id && data.boot_id !== this.initial_boot_id);
        }
        return true;
    }

    async do_fetch(callbackSuccess, callbackError) {
        const await_connexion = this.await_connexion;
        const interval = this.interval;
        const max_ping = this.max_ping;
        const self = this;

        let i = 0;

        async function handler() {
            try {
                const res = await fetch("/api/base/ping", { cache: "no-store" });
                if (res.status === 200) {
                    const data = await res.json().catch(() => null);
                    if (self._isNewBoot(data)) {
                        if (self.desable_page) {
                            self._enable_page();
                        }
                        if (typeof callbackSuccess === "function") {
                            callbackSuccess(data);
                        }
                        return true;
                    }
                }
            } catch (err) {
                // Network error expected while server is restarting
            }

            if (!await_connexion || i >= max_ping) {
                if (self.desable_page) {
                    self._enable_page();
                }
                if (typeof callbackError === "function") {
                    callbackError();
                }
                return false;
            }

            i++;
            setTimeout(handler, interval);
        }

        // Wait a tiny bit before starting the ping loops to let the server actually shut down
        setTimeout(handler, 800);
    }

    _desable_page(message) {
        let overlay = document.getElementById("ping-server-overlay");
        if (!overlay) {
            overlay = document.createElement("div");
            overlay.id = "ping-server-overlay";
            overlay.innerHTML = `
                <div style="position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; background: rgba(0, 42, 78, 0.6); backdrop-filter: blur(8px); display: flex; flex-direction: column; align-items: center; justify-content: center; z-index: 999999; color: white; font-family: 'Inter', sans-serif;">
                    <div style="width: 50px; height: 50px; border: 4px solid rgba(255,255,255,0.3); border-radius: 50%; border-top-color: #0395D1; animation: spin 1s linear infinite; margin-bottom: 20px;"></div>
                    <h5 style="margin: 0; font-weight: 600; text-align: center; max-width: 80%; line-height: 1.5; text-shadow: 0 2px 4px rgba(0,0,0,0.3);" id="ping-server-message">${message}</h5>
                </div>
                <style>
                    @keyframes spin {
                        to { transform: rotate(360deg); }
                    }
                </style>
            `;
            document.body.appendChild(overlay);
        } else {
            document.getElementById("ping-server-message").innerText = message;
        }
    }

    _enable_page() {
        const overlay = document.getElementById("ping-server-overlay");
        if (overlay) {
            overlay.remove();
        }
    }
}

window.PingSever = PingSever;
export default PingSever;