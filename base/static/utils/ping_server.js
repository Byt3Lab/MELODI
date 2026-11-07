class r{constructor(e={}){this.desable_page=e.desable_page!==void 0?e.desable_page:!0,this.await_connexion=e.await_connexion!==void 0?e.await_connexion:!0,this.max_ping=e.max_ping||30,this.interval=e.interval||2e3,this.message=e.message||"Op\xE9ration en cours. Red\xE9marrage de Melodi, veuillez patienter..."}async ping(e,t){this.desable_page&&this._desable_page(this.message),await this.do_fetch(e,t)}async do_fetch(e,t){const s=this.await_connexion,o=this.interval,d=this.max_ping,i=this;let n=0;async function a(){try{if((await fetch("/api/base/ping")).status===200)return i.desable_page&&i._enable_page(),typeof e=="function"&&e(),!0}catch{}if(!s||n>=d)return i.desable_page&&i._enable_page(),typeof t=="function"&&t(),!1;n++,setTimeout(a,o)}setTimeout(a,1e3)}_desable_page(e){let t=document.getElementById("ping-server-overlay");t?document.getElementById("ping-server-message").innerText=e:(t=document.createElement("div"),t.id="ping-server-overlay",t.innerHTML=`
                <div style="position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; background: rgba(0, 42, 78, 0.6); backdrop-filter: blur(8px); display: flex; flex-direction: column; align-items: center; justify-content: center; z-index: 999999; color: white; font-family: 'Inter', sans-serif;">
                    <div style="width: 50px; height: 50px; border: 4px solid rgba(255,255,255,0.3); border-radius: 50%; border-top-color: #0395D1; animation: spin 1s linear infinite; margin-bottom: 20px;"></div>
                    <h5 style="margin: 0; font-weight: 600; text-align: center; max-width: 80%; line-height: 1.5; text-shadow: 0 2px 4px rgba(0,0,0,0.3);" id="ping-server-message">${e}</h5>
                </div>
                <style>
                    @keyframes spin {
                        to { transform: rotate(360deg); }
                    }
                </style>
            `,document.body.appendChild(t))}_enable_page(){const e=document.getElementById("ping-server-overlay");e&&e.remove()}}window.PingSever=r;var p=r;export{p as default};
//# sourceMappingURL=ping_server.js.map
