import{createApp as r}from"/static/base/melodiJS/index.js";import{router as a}from"./router.js";import{store as n}from"./store.js";function o(){const t=document.getElementById("appearance-app");if(!t)return;const e=r({template:`
      <div class="appearance-spa-root">
        <router-view></router-view>
      </div>
    `});e.use(a),e.use(n),e.mount(t)}document.readyState==="loading"?document.addEventListener("DOMContentLoaded",o):setTimeout(o,0);
//# sourceMappingURL=app.js.map
