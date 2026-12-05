import { reactive } from 'vue';
import { fetchSongUrl } from '../api';
import { toSecureUrl } from '../url';
import { getBpmInfo } from '../bpm';

const CACHE_PREFIX = 'netease-audio:v3:';
const ANALYSIS_SECONDS = 60;

const state = reactive({
    bpm: null,
    originalBpm: null,
    key: null,
    keyScale: null,
    integratedLoudness: null,
    loudnessRange: null,
    loading: false,
    error: ''
});

const cache = new Map();
let requestSeq = 0;
let essentiaPromise = null;

function toFiniteNumber(value) {
    if (value === null || value === undefined || value === '') return null;
    const number = Number(value);
    return Number.isFinite(number) ? number : null;
}

function getCachedAnalysis(songId) {
    if (cache.has(songId)) return cache.get(songId);

    try {
        const raw = localStorage.getItem(CACHE_PREFIX + songId);
        if (raw) {
            const parsed = JSON.parse(raw);
            const info = getBpmInfo(Number(parsed.raw ?? parsed.bpm));
            if (Number.isFinite(info.bpm) && info.bpm > 0) {
                const entry = {
                    originalBpm: info.raw,
                    bpm: info.bpm,
                    key: parsed.key || null,
                    keyScale: parsed.scale || null,
                    integratedLoudness: toFiniteNumber(parsed.integratedLoudness),
                    loudnessRange: toFiniteNumber(parsed.loudnessRange)
                };
                cache.set(songId, entry);
                return entry;
            }
        }
    } catch (e) {
        // 忽略隐私模式下的存储异常
    }

    return null;
}

function setCachedAnalysis(songId, analysis) {
    const entry = {
        originalBpm: analysis.raw,
        bpm: analysis.bpm,
        key: analysis.key || null,
        keyScale: analysis.keyScale || null,
        integratedLoudness: analysis.integratedLoudness,
        loudnessRange: analysis.loudnessRange
    };
    cache.set(songId, entry);
    try {
        localStorage.setItem(CACHE_PREFIX + songId, JSON.stringify({
            raw: analysis.raw,
            bpm: analysis.bpm,
            key: analysis.key,
            scale: analysis.keyScale,
            integratedLoudness: analysis.integratedLoudness,
            loudnessRange: analysis.loudnessRange
        }));
    } catch (e) {
        // 忽略
    }
}

async function loadEssentia() {
    if (!essentiaPromise) {
        essentiaPromise = Promise.all([
            import('essentia.js/dist/essentia.js-core.es.js'),
            import('essentia.js/dist/essentia-wasm.es.js')
        ]).then(([core, wasm]) => new core.default(wasm.EssentiaWASM));
    }
    return essentiaPromise;
}

function decodeAudio(context, arrayBuffer) {
    return new Promise((resolve, reject) => {
        context.decodeAudioData(arrayBuffer, resolve, reject);
    });
}

function toMono(audioBuffer) {
    const length = audioBuffer.length;
    const mono = new Float32Array(length);

    if (audioBuffer.numberOfChannels === 1) {
        mono.set(audioBuffer.getChannelData(0));
        return mono;
    }

    const left = audioBuffer.getChannelData(0);
    const right = audioBuffer.getChannelData(1);
    for (let i = 0; i < length; i += 1) {
        mono[i] = (left[i] + right[i]) * 0.5;
    }
    return mono;
}

function getChannelSegment(audioBuffer, channelIndex, maxSamples) {
    const index = Math.min(channelIndex, audioBuffer.numberOfChannels - 1);
    return audioBuffer.getChannelData(index).subarray(0, maxSamples);
}

export function useBpm() {
    async function analyze(song) {
        const token = ++requestSeq;
        state.error = '';

        const cached = getCachedAnalysis(song.id);
        if (cached) {
            state.bpm = cached.bpm;
            state.originalBpm = cached.originalBpm;
            state.key = cached.key;
            state.keyScale = cached.keyScale;
            state.integratedLoudness = cached.integratedLoudness;
            state.loudnessRange = cached.loudnessRange;
            state.loading = false;
            return;
        }

        state.bpm = null;
        state.originalBpm = null;
        state.key = null;
        state.keyScale = null;
        state.integratedLoudness = null;
        state.loudnessRange = null;
        state.loading = true;

        let audioContext = null;

        try {
            let urlData = await fetchSongUrl(song.id, 'standard');
            if (token !== requestSeq) return;
            if (!urlData?.url) {
                urlData = await fetchSongUrl(song.id, 'exhigh');
            }
            if (!urlData?.url) {
                throw new Error('无法获取音频地址');
            }

            const audioUrl = toSecureUrl(urlData.url);
            const response = await fetch(audioUrl);
            if (!response.ok) {
                throw new Error(`音频下载失败（${response.status}）`);
            }

            const arrayBuffer = await response.arrayBuffer();
            if (token !== requestSeq) return;

            const AudioCtx = window.AudioContext || window.webkitAudioContext;
            if (!AudioCtx) {
                throw new Error('当前浏览器不支持 Web Audio API');
            }
            audioContext = new AudioCtx();
            const audioBuffer = await decodeAudio(audioContext, arrayBuffer);
            const sampleRate = audioBuffer.sampleRate;
            const mono = toMono(audioBuffer);
            const maxSamples = Math.min(mono.length, Math.floor(sampleRate * ANALYSIS_SECONDS));
            const segment = mono.subarray(0, maxSamples);
            const leftSegment = getChannelSegment(audioBuffer, 0, maxSamples);
            const rightSegment = getChannelSegment(audioBuffer, 1, maxSamples);

            const essentia = await loadEssentia();
            if (token !== requestSeq) return;

            const vector = essentia.arrayToVector(segment);
            const leftVector = essentia.arrayToVector(leftSegment);
            const rightVector = rightSegment === leftSegment
                ? leftVector
                : essentia.arrayToVector(rightSegment);
            let rawBpm = 0;
            let keyResult = null;
            let integratedLoudness = null;
            let loudnessRange = null;

            try {
                rawBpm = essentia.PercivalBpmEstimator(
                    vector,
                    1024,
                    2048,
                    128,
                    128,
                    210,
                    50,
                    sampleRate
                ).bpm;

                try {
                    keyResult = essentia.KeyExtractor(
                        vector,
                        true,
                        4096,
                        4096,
                        12,
                        3500,
                        60,
                        25,
                        0.2,
                        'bgate',
                        sampleRate,
                        0.0001,
                        440,
                        'cosine',
                        'hann'
                    );
                } catch (e) {
                    keyResult = null;
                }

                let loudnessResult = null;
                try {
                    loudnessResult = essentia.LoudnessEBUR128(
                        leftVector,
                        rightVector,
                        0.1,
                        sampleRate,
                        false
                    );
                    integratedLoudness = toFiniteNumber(loudnessResult.integratedLoudness);
                    loudnessRange = toFiniteNumber(loudnessResult.loudnessRange);
                } catch (e) {
                    integratedLoudness = null;
                    loudnessRange = null;
                } finally {
                    loudnessResult?.momentaryLoudness?.delete?.();
                    loudnessResult?.shortTermLoudness?.delete?.();
                }
            } finally {
                vector.delete?.();
                if (rightVector !== leftVector) {
                    rightVector.delete?.();
                }
                leftVector.delete?.();
            }

            if (!Number.isFinite(rawBpm) || rawBpm <= 0) {
                throw new Error('无法识别 BPM');
            }

            const bpmInfo = getBpmInfo(rawBpm);
            const analysis = {
                raw: bpmInfo.raw,
                bpm: bpmInfo.bpm,
                key: keyResult?.key || '',
                keyScale: keyResult?.scale || '',
                integratedLoudness,
                loudnessRange
            };
            setCachedAnalysis(song.id, analysis);

            if (token === requestSeq) {
                state.originalBpm = analysis.raw;
                state.bpm = analysis.bpm;
                state.key = analysis.key || null;
                state.keyScale = analysis.keyScale || null;
                state.integratedLoudness = analysis.integratedLoudness;
                state.loudnessRange = analysis.loudnessRange;
                state.loading = false;
            }
        } catch (e) {
            if (token === requestSeq) {
                state.bpm = null;
                state.originalBpm = null;
                state.key = null;
                state.keyScale = null;
                state.integratedLoudness = null;
                state.loudnessRange = null;
                state.error = e.message || '音频分析失败';
                state.loading = false;
            }
        } finally {
            if (audioContext) {
                try {
                    await audioContext.close();
                } catch (e) {
                    // 忽略关闭异常
                }
            }
        }
    }

    function reset() {
        requestSeq += 1;
        state.bpm = null;
        state.originalBpm = null;
        state.key = null;
        state.keyScale = null;
        state.integratedLoudness = null;
        state.loudnessRange = null;
        state.loading = false;
        state.error = '';
    }

    return { state, analyze, reset };
}
