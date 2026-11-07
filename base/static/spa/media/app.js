import{createApp as r}from"/static/base/melodiJS/index.js";import{router as i}from"./router.js";import{store as d}from"./store.js";function o(){const t=document.getElementById("media-app");if(!t)return;const e=r({template:`
      <div class="media-spa-root">
        <router-view></router-view>
      </div>
    `});e.use(i),e.use(d),e.mount(t)}document.readyState==="loading"?document.addEventListener("DOMContentLoaded",o):setTimeout(o,0);
//# sourceMappingURL=app.js.map
