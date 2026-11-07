import{createApp as r}from"/static/base/melodiJS/index.js";import{router as s}from"./router.js";import{store as n}from"./store.js";function o(){const t=document.getElementById("users-app");if(!t)return;const e=r({template:`
      <div class="users-spa-root">
        <router-view></router-view>
      </div>
    `});e.use(s),e.use(n),e.mount(t)}document.readyState==="loading"?document.addEventListener("DOMContentLoaded",o):setTimeout(o,0);
//# sourceMappingURL=app.js.map
