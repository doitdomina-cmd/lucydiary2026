const CACHE_PREFIX = 'royalty-pwa-';
const CACHE_NAME = CACHE_PREFIX + 'v5';
const SHELL_FILES = ['./', './royalty-manifest.json', './royalty-icon-256.png?v=2'];

self.addEventListener('install', (e) => {
    e.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_FILES)));
    self.skipWaiting();
});

// 이 앱의 옛 저장분만 지운다 (같은 주소를 쓰는 다른 앱의 저장분은 건드리지 않는다)
self.addEventListener('activate', (e) => {
    e.waitUntil(
        caches.keys()
            .then((keys) => Promise.all(keys.filter((k) => k.startsWith(CACHE_PREFIX) && k !== CACHE_NAME).map((k) => caches.delete(k))))
            .then(() => self.clients.claim())
    );
});

// 앱 파일은 항상 최신 버전을 우선 받아오고, 네트워크가 끊겼을 때만 저장해 둔 것을 쓴다.
// 다른 사이트 것은 화면에 필요한 스크립트·모양·글꼴만 저장한다 (구글 클라우드 통신은 건드리지 않는다)
self.addEventListener('fetch', (e) => {
    const req = e.request;
    if (req.method !== 'GET') return;
    const own = req.url.startsWith(self.location.origin + '/');
    if (!own && !['script', 'style', 'font'].includes(req.destination)) return;
    e.respondWith(
        (own ? fetch(req, { cache: 'no-cache' }) : fetch(req))
            .then((res) => {
                if (res.ok || res.type === 'opaque') {
                    const copy = res.clone();
                    e.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {}));
                }
                return res;
            })
            .catch(() => caches.open(CACHE_NAME).then((cache) => cache.match(req).then((hit) => hit || (req.mode === 'navigate' ? cache.match('./') : undefined)))
                .then((hit) => hit || Response.error()))
    );
});
