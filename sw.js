// sw.js — 站点 Service Worker
//
// 缓存策略：
//   1. 页面导航（HTML）：缓存优先 + 后台更新，离线时回退 /offline.html
//   2. files.json：网络优先，保证资料列表始终是最新的
//   3. 其他同源静态资源：缓存优先并后台更新（stale-while-revalidate）
//
// 修改本文件或需要强制刷新缓存时，递增 CACHE_VERSION 即可。

const CACHE_VERSION = 'lmz-site-v3';
const OFFLINE_URL = '/offline.html';

// 安装时预缓存的核心页面（单个失败不影响整体安装）
const PRECACHE_URLS = [
    '/',
    '/index.html',
    '/download.html',
    '/offline.html',
    '/manifest.json',
    '/favicon.ico',
];

self.addEventListener('install', event => {
    event.waitUntil((async () => {
        const cache = await caches.open(CACHE_VERSION);
        await Promise.all(
            PRECACHE_URLS.map(url => cache.add(url).catch(() => {}))
        );
        await self.skipWaiting();
    })());
});

self.addEventListener('activate', event => {
    event.waitUntil((async () => {
        const names = await caches.keys();
        await Promise.all(
            names
                .filter(name => (name.startsWith('lmz-site-') || name === 'download-center-v1') && name !== CACHE_VERSION)
                .map(name => caches.delete(name))
        );
        await self.clients.claim();
    })());
});

async function networkFirst(request, fallbackUrl) {
    try {
        const response = await fetch(request);
        if (response && response.ok) {
            const cache = await caches.open(CACHE_VERSION);
            cache.put(request, response.clone());
        }
        return response;
    } catch (err) {
        const cached = await caches.match(request);
        if (cached) return cached;
        if (fallbackUrl) {
            const fallback = await caches.match(fallbackUrl);
            if (fallback) return fallback;
        }
        throw err;
    }
}

async function staleWhileRevalidate(request) {
    const cache = await caches.open(CACHE_VERSION);
    const cached = await cache.match(request);
    const network = fetch(request)
        .then(response => {
            if (response && response.ok) {
                cache.put(request, response.clone());
            }
            return response;
        })
        .catch(() => null);

    return cached || (await network) || Response.error();
}

self.addEventListener('fetch', event => {
    const { request } = event;

    // 只处理同源的 GET 请求；带 Range 的请求（音视频/大文件）交给浏览器
    if (request.method !== 'GET' || request.headers.has('range')) return;

    const url = new URL(request.url);
    if (url.origin !== self.location.origin) return;

    // 页面导航：缓存优先 + 后台更新（stale-while-revalidate），离线时回退 /offline.html
    // 部署新版本后，用户第一次重访可能拿到旧页面，但新版本已在后台写入缓存，下次访问即为新版。
    // 需要立即生效时递增 CACHE_VERSION。
    if (request.mode === 'navigate') {
        event.respondWith((async () => {
            const cache = await caches.open(CACHE_VERSION);
            const cached = await cache.match(request);
            const network = fetch(request)
                .then(response => {
                    if (response && response.ok) {
                        cache.put(request, response.clone());
                    }
                    return response;
                })
                .catch(() => null);
            event.waitUntil(network.catch(() => {}));
            if (cached) return cached;
            const fresh = await network;
            if (fresh) return fresh;
            const offline = await cache.match(OFFLINE_URL);
            return offline || Response.error();
        })());
        return;
    }

    // 资料列表：必须保持最新
    if (url.pathname === '/files.json') {
        event.respondWith(networkFirst(request));
        return;
    }

    // 其他静态资源
    event.respondWith(staleWhileRevalidate(request));
});
