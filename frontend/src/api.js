const SEARCH_LIMIT = 50;

async function readJson(response) {
    let data = null;
    try {
        data = await response.json();
    } catch (e) {
        // 非 JSON 响应交给下面的错误处理
    }

    if (!response.ok || !data || data.success === false) {
        throw new Error((data && data.message) || `请求失败（${response.status}）`);
    }

    return data;
}

export async function searchSongs(keyword, limit = SEARCH_LIMIT) {
    const response = await fetch('/Search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({
            keyword,
            limit: String(limit)
        })
    });

    const data = await readJson(response);
    if (!Array.isArray(data.data)) {
        throw new Error(data.message || '搜索失败，请重试');
    }
    return data.data;
}

export async function fetchSongUrl(songId, level = 'exhigh') {
    const response = await fetch('/Song_V1', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({
            url: String(songId),
            level,
            type: 'url'
        })
    });

    const data = await readJson(response);
    return data.data && data.data.url ? data.data : null;
}

export async function fetchAuthStatus() {
    const response = await fetch('/api/auth/status');
    const data = await readJson(response);
    return data.data || { logged_in: false, profile: {} };
}

export async function createLoginQr() {
    const response = await fetch('/api/login/qr', { method: 'POST' });
    const data = await readJson(response);
    return data.data || {};
}

export async function pollLoginQr() {
    const response = await fetch('/api/login/qr/poll');
    const data = await readJson(response);
    return data.data || { status: 'waiting' };
}

export async function logoutAccount() {
    const response = await fetch('/api/auth/logout', { method: 'POST' });
    const data = await readJson(response);
    return data.data || { logged_in: false };
}

export async function fetchLyrics(songId) {
    const response = await fetch('/Song_V1', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({
            url: String(songId),
            type: 'lyric'
        })
    });

    const data = await readJson(response);
    const payload = data.data || {};

    return {
        lyric: payload.lrc?.lyric || '',
        translated: payload.tlyric?.lyric || ''
    };
}
