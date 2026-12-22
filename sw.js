// Cache limitado aos arquivos-base da aplicação: nenhuma versão query,
// PDF, resposta de monitoramento ou recurso de terceiros fica no armazenamento.
const CACHE_NAME = "missal-diario-20261222-d2fd26582df9";
const SHELL = [
  "./", "./index.html", "./data.js", "./status.js", "./devocoes.js",
  "./manifest.webmanifest", "./app-icon.svg",
  "./app-icon-180.png", "./app-icon-192.png", "./app-icon-512.png",
  "./brand-logo.png", "./brand-logo.webp"
];
const FILES = new Set(["index.html","data.js","status.js","devocoes.js","manifest.webmanifest","app-icon.svg","app-icon-180.png","app-icon-192.png","app-icon-512.png","brand-logo.png", "brand-logo.webp"]);
function cacheKey(url) {
  const root=new URL(self.registration.scope).pathname;
  if(!url.pathname.startsWith(root)) return null;
  const relative=url.pathname.substring(root.length);
  const file=relative || "index.html";
  if(!FILES.has(file)) return null;
  return new URL("./"+file,self.registration.scope).toString();
}
self.addEventListener("install",event=>{
  event.waitUntil(caches.open(CACHE_NAME).then(cache=>cache.addAll(SHELL)));
  self.skipWaiting();
});
self.addEventListener("activate",event=>{
  event.waitUntil((async()=>{
    const keys=await caches.keys();
    await Promise.all(keys.filter(k=>k.startsWith("missal-diario-") && k!==CACHE_NAME)
      .map(k=>caches.delete(k)));
    await self.clients.claim();
  })());
});
self.addEventListener("fetch",event=>{
  const req=event.request;
  if(req.method!=="GET") return;
  const url=new URL(req.url);
  if(url.origin!==self.location.origin) return;
  const key=cacheKey(url);
  if(!key) return;
  // Rede primeiro, mas sem deixar a pessoa esperando com sinal fraco (ex.:
  // dentro da igreja): se a rede não responde em 4 s e há cópia salva, usa a
  // cópia; a resposta da rede, quando chegar, atualiza a cópia para a próxima vez.
  const network=fetch(req,{cache:"no-store"}).then(async res=>{
    if(res.ok){
      const store=await caches.open(CACHE_NAME);
      await store.put(key,res.clone());
    }
    return res;
  });
  event.waitUntil(network.catch(()=>{}));
  event.respondWith((async()=>{
    try{
      const cachedNow=await caches.match(key);
      if(!cachedNow) return await network;
      const slow=new Promise(resolve=>setTimeout(()=>resolve(null),4000));
      const res=await Promise.race([network,slow]);
      return res || cachedNow;
    }catch(error){
      const cached=await caches.match(key);
      if(cached)return cached;
      if(req.mode==="navigate"){
        const fallback=await caches.match(new URL("./index.html",self.registration.scope).toString());
        if(fallback)return fallback;
      }
      return new Response("Offline",{status:503,statusText:"Offline"});
    }
  })());
});
