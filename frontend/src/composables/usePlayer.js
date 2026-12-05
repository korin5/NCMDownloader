import { computed, reactive } from 'vue';
import { fetchSongUrl } from '../api';
import { toSecureUrl } from '../url';

const PLAYBACK_LEVEL = 'exhigh';

const state = reactive({
    currentSongId: null,
    playing: false,
    loadingId: null,
    currentTime: 0,
    duration: 0
});

const progress = computed(() => {
    if (!state.duration) return 0;
    return Math.min(100, (state.currentTime / state.duration) * 100);
});

let audio = null;
let playSeq = 0;

function ensureAudio() {
    if (audio) return audio;

    audio = new Audio();
    audio.preload = 'none';
    audio.id = 'audio-player';
    audio.style.display = 'none';
    document.body.appendChild(audio);

    audio.addEventListener('timeupdate', () => {
        state.currentTime = audio.currentTime || 0;
        state.duration = Number.isFinite(audio.duration) ? audio.duration : 0;
    });

    audio.addEventListener('ended', () => {
        state.playing = false;
        state.currentTime = 0;
    });

    return audio;
}

function resetProgress() {
    state.currentTime = 0;
    state.duration = 0;
}

async function playCurrent(song, token) {
    const data = await fetchSongUrl(song.id, PLAYBACK_LEVEL);
    if (token !== playSeq) return;

    if (!data || !data.url) {
        throw new Error('无法播放该歌曲，请稍后重试');
    }

    const el = ensureAudio();
    el.src = toSecureUrl(data.url);
    await el.play();

    if (token !== playSeq) {
        el.pause();
        return;
    }

    state.playing = true;
    state.loadingId = null;
}

export function usePlayer() {
    function stop() {
        playSeq++;

        if (audio) {
            audio.pause();
            audio.removeAttribute('src');
            audio.load();
        }

        state.currentSongId = null;
        state.playing = false;
        state.loadingId = null;
        resetProgress();
    }

    async function toggle(song) {
        if (state.loadingId === song.id) return;

        const el = ensureAudio();

        if (state.currentSongId === song.id && el.getAttribute('src')) {
            if (state.playing) {
                el.pause();
                state.playing = false;
            } else {
                try {
                    await el.play();
                    state.playing = true;
                } catch (e) {
                    state.playing = false;
                    alert('播放失败，请重试');
                }
            }
            return;
        }

        if (!song.play_quality) {
            alert('当前账号无法播放该歌曲');
            return;
        }

        const token = ++playSeq;
        el.pause();
        state.currentSongId = song.id;
        state.playing = false;
        state.loadingId = song.id;
        resetProgress();

        try {
            await playCurrent(song, token);
        } catch (e) {
            if (token !== playSeq) return;
            stop();
            alert(e.message || '播放失败，请重试');
        }
    }

    function seek(ratio) {
        const el = ensureAudio();
        if (!Number.isFinite(el.duration) || !el.duration) return;

        const safeRatio = Math.min(1, Math.max(0, ratio));
        el.currentTime = safeRatio * el.duration;
        state.currentTime = el.currentTime;
    }

    return { state, progress, toggle, seek, stop };
}
