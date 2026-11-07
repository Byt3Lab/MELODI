async function n(a){const r=await a.arrayBuffer(),t=await crypto.subtle.digest("SHA-256",r);return Array.from(new Uint8Array(t)).map(e=>e.toString(16).padStart(2,"0")).join("")}export{n as default};
//# sourceMappingURL=calculateSHA256.js.map
