// Cache limitado aos arquivos-base da aplicação: nenhuma versão query,
// PDF, resposta de monitoramento ou recurso de terceiros fica no armazenamento.
const CACHE_NAME = "missal-diario-20261223-27d8c2716518";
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
  // "no-cache" pergunta ao servidor se cada arquivo mudou (o que não mudou não é baixado de novo).
  event.waitUntil(caches.open(CACHE_NAME)
    .then(cache=>cache.addAll(SHELL.map(file=>new Request(file,{cache:"no-cache"}))))
    .catch(error=>{
      // Aparelho sem espaço: a versão nova entra assim mesmo, senão a antiga ficaria presa na tela.
      // Internet que caiu no meio: esta instalação é descartada e o navegador tenta de novo depois.
      if(!error || error.name!=="QuotaExceededError") throw error;
    }));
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
// Cópia salva de um arquivo; com o armazenamento bloqueado ou estragado, segue sem cópia.
async function savedCopy(key) {
  try{ return await caches.match(key); }catch(_error){ return undefined; }
}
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
    if(!res.ok) return res;
    const copy=res.clone();
    await res.clone().arrayBuffer();   // download cortado no meio vira erro aqui, e fica a cópia salva
    try{
      const store=await caches.open(CACHE_NAME);
      await store.put(key,copy);
    }catch(_error){/* aparelho sem espaço: mostra o arquivo novo sem guardar */}
    return res;
  });
  event.waitUntil(network.catch(()=>{}));
  event.respondWith((async()=>{
    const saved=await savedCopy(key);
    const slow=new Promise(resolve=>{ if(saved) setTimeout(()=>resolve(null),4000); });
    const res=await Promise.race([network.catch(()=>null),slow]);
    if(res && res.status<400) return res;
    // Sem rede, rede lenta ou página de erro do servidor (404, 500, 503…): vale a cópia salva.
    if(saved) return saved;
    if(res) return res;
    if(req.mode==="navigate"){
      const page=await savedCopy(new URL("./index.html",self.registration.scope).toString());
      if(page) return page;
    }
    return new Response("Offline",{status:503,statusText:"Offline"});
  })());
});
