import{createApp as s}from"/static/base/melodiJS/index.js";import{router as d}from"./router.js";import{store as r}from"./store.js";function i(){const a=document.getElementById("contacts-app");if(!a)return;const c=new URLSearchParams(window.location.search),o=c.get("contact_id")||c.get("id"),e=window.location.pathname||"",t=window.location.hash||"";o&&(!t||t==="#"||t==="#/")?e.includes("edit")?window.location.hash=`#/edit/${encodeURIComponent(o)}`:window.location.hash=`#/view/${encodeURIComponent(o)}`:(e.includes("/add")||e.includes("/new"))&&(!t||t==="#"||t==="#/")&&(window.location.hash="#/new");const n=s({template:`
      <div class="contacts-spa-root">
        <router-view></router-view>
      </div>
    `});n.use(d),n.use(r),n.mount(a)}document.readyState==="loading"?document.addEventListener("DOMContentLoaded",i):setTimeout(i,0);
//# sourceMappingURL=app.js.map
