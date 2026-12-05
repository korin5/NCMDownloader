import { reactive } from 'vue';
import { QUALITY_LABEL } from '../qualities';
import { writeAudioTags } from '../audioTags';
import { isSecurePage, toSecureUrl } from '../url';

const state = reactive({
    keys: {}
});

function keyOf(song, quality) {
    return `${song.id}:${quality}`;
}

function sanitizeFilename(name) {
    return String(name || '')
        .replace(/[<>:"/\\|?*\u0000-\u001f]/g, '')
        .trim()
        .replace(/[. ]+$/g, '');
}

export function useDownloader() {
    async function download(song, quality) {
        const key = keyOf(song, quality);
        if (state.keys[key]) return;

        state.keys[key] = true;

        try {
            // 只向后端解析直链，音频由浏览器直接从 CDN 下载
            const response = await fetch('/Song_V1', {
                method: 'POST',
                headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                body: new URLSearchParams({
                    url: String(song.id),
                    level: quality,
                    type: 'url'
                })
            });

            let data = null;
            try {
                data = await response.json();
            } catch (e) {
                // 非 JSON 错误响应
            }

            if (!response.ok || !data || data.success === false) {
                throw new Error((data && data.message) || '下载失败，请重试');
            }

            const info = data.data || {};
            if (!info.url) {
                throw new Error('无法获取下载链接，可能是版权限制或音质不支持');
            }

            // 后端发生降级时提示，保持与严格模式一致的行为
            if (info.level && info.level !== quality) {
                const actual = info.quality_name || QUALITY_LABEL[info.level] || info.level;
                throw new Error(`当前账号暂不支持「${QUALITY_LABEL[quality] || quality}」，实际可获取：${actual}`);
            }

            // 直链通常是 http，HTTPS 页面下会被浏览器按混合内容拦截，优先升级为 HTTPS
            const playUrl = toSecureUrl(info.url);
            let fileResponse;
            try {
                fileResponse = await fetch(playUrl);
            } catch (e) {
                // HTTPS 页面下不要回退到 HTTP，否则只会产生 mixed-content 拦截
                if (playUrl === info.url || isSecurePage()) throw e;
                fileResponse = await fetch(info.url);
            }
            if (!fileResponse.ok) {
                throw new Error('音频下载失败，请重试');
            }

            const rawBlob = await fileResponse.blob();
            const extension = info.type || 'mp3';

            // 在内存中补写曲名/歌手/专辑/封面标签，失败则保留原始文件
            let blob = rawBlob;
            try {
                blob = await writeAudioTags(rawBlob, extension, song);
            } catch (e) {
                blob = rawBlob;
            }

            const base = sanitizeFilename(
                [song.name, song.artists].filter(Boolean).join(' - ')
            ) || `music_${song.id}`;
            const objectUrl = URL.createObjectURL(blob);
            const link = document.createElement('a');

            link.href = objectUrl;
            link.download = `${base}.${extension}`;
            document.body.appendChild(link);
            link.click();
            link.remove();
            URL.revokeObjectURL(objectUrl);
        } catch (e) {
            const message = e && e.message === 'Failed to fetch'
                ? '网络请求失败：可能是网络/CDN 被拦截，或 HTTPS 页面加载 HTTP 资源被浏览器阻止'
                : (e && e.message) || '下载失败，请重试';
            alert(message);
        } finally {
            state.keys[key] = false;
        }
    }

    return { state, download };
}
