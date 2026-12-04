import { reactive } from 'vue';

const state = reactive({
    keys: {}
});

function keyOf(song, quality) {
    return `${song.id}:${quality}`;
}

export function useDownloader() {
    async function download(song, quality) {
        const key = keyOf(song, quality);
        if (state.keys[key]) return;

        state.keys[key] = true;

        try {
            const response = await fetch('/Download', {
                method: 'POST',
                headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                body: new URLSearchParams({
                    id: String(song.id),
                    quality,
                    strict: '1'
                })
            });

            if (!response.ok) {
                let message = '';
                try {
                    const data = await response.json();
                    message = data.message || '';
                } catch (e) {
                    // 非 JSON 错误响应
                }
                throw new Error(message || '下载失败，请重试');
            }

            const blob = await response.blob();
            const encodedFilename = response.headers.get('X-Download-Filename');
            const filename = encodedFilename ? decodeURIComponent(encodedFilename) : 'music.flac';
            const url = URL.createObjectURL(blob);
            const link = document.createElement('a');

            link.href = url;
            link.download = filename;
            document.body.appendChild(link);
            link.click();
            link.remove();
            URL.revokeObjectURL(url);
        } catch (e) {
            alert(e.message || '下载失败，请重试');
        } finally {
            state.keys[key] = false;
        }
    }

    return { state, download };
}
