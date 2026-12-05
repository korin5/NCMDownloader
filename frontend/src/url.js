// 页面为 HTTPS 时，加载/请求 HTTP 资源会被浏览器按混合内容（mixed-content）拦截。
// 网易云 CDN 同时支持 HTTPS，统一升级即可。

export function toSecureUrl(url) {
    return String(url || '').replace(/^http:\/\//, 'https://');
}

export function isSecurePage() {
    return typeof window !== 'undefined' && window.location.protocol === 'https:';
}
