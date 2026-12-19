const CACHE='afycore-shell-v3';
const SHELL=['/','/index.html','/app.js','/styles.css','/premium.css','/manifest.webmanifest','/assets/AFYACORE-logo.webp','/assets/afyacore-mark.svg','/assets/fonts/montserrat-latin.woff2','/assets/fonts/instrument-serif-italic-latin.woff2'];
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(SHELL))));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(key=>key!==CACHE).map(key=>caches.delete(key))))));
self.addEventListener('fetch',event=>{
  const url=new URL(event.request.url);
  if(url.origin!==location.origin||url.pathname.startsWith('/api/'))return;
  if(event.request.method!=='GET')return;
  event.respondWith(fetch(event.request).then(response=>{if(response.ok)caches.open(CACHE).then(cache=>cache.put(event.request,response.clone()));return response;}).catch(()=>caches.match(event.request).then(response=>response||caches.match('/'))));
});
