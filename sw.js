// Cache only the ShareSave shell; never cache submitted links, media or tokens.
const CACHE = "sharesave-shell-v4";
const SCOPE = self.registration.scope;
const assets = ["./", "./index.html", "./manifest.webmanifest", "./icon-192.png", "./icon-512.png"].map(p=>new URL(p,SCOPE).href);
const shell = new URL("./index.html",SCOPE).href;
self.addEventListener("install",event=>event.waitUntil((async()=>{
 const cache=await caches.open(CACHE);
 await cache.addAll(assets);
 await self.skipWaiting();
})()));
self.addEventListener("activate",event=>event.waitUntil((async()=>{
 for(const key of await caches.keys())if(key.startsWith("sharesave-shell-")&&key!==CACHE)await caches.delete(key);
 await self.clients.claim();
})()));
self.addEventListener("fetch",event=>{
 const req=event.request;
 if(req.method!=="GET")return;
 // Exact URLs only; no API calls or cross-origin requests.
 if(!assets.includes(req.url))return;
 event.respondWith((async()=>{
  const cache=await caches.open(CACHE);
  try{
   const res=await fetch(req);
   if(res.ok)await cache.put(req.url,res.clone());
   return res;
  }catch(err){
   const saved=await cache.match(req.url);
   if(saved)return saved;
   if(req.mode==="navigate"){const fallback=await cache.match(shell);if(fallback)return fallback}
   throw err;
  }
 })());
});
