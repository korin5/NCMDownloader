<script setup>
import { computed, ref, watch } from 'vue';
import { parseLyric } from '../lyrics';
import { getAliasText } from '../song';

const props = defineProps({
    song: { type: Object, required: true },
    lyrics: { type: String, default: '' },
    loading: { type: Boolean, default: false },
    error: { type: String, default: '' },
    bpm: { type: Number, default: null },
    originalBpm: { type: Number, default: null },
    keyName: { type: String, default: '' },
    keyScale: { type: String, default: '' },
    integratedLoudness: { type: Number, default: null },
    loudnessRange: { type: Number, default: null },
    bpmLoading: { type: Boolean, default: false },
    bpmError: { type: String, default: '' }
});

defineEmits(['close']);

const coverError = ref(false);
const coverDownloading = ref(false);

const coverUrl = computed(() => {
    return props.song.picUrl ? props.song.picUrl.replace(/^http:\/\//, 'https://') : '';
});

// 下载时尽量获取原图：去掉 CDN 的缩略参数（如 ?param=300y300）
const coverDownloadUrl = computed(() => {
    if (!coverUrl.value) return '';
    try {
        const url = new URL(coverUrl.value);
        url.searchParams.delete('param');
        return url.toString();
    } catch (e) {
        return coverUrl.value;
    }
});

const aliasText = computed(() => getAliasText(props.song));
const lyricLines = computed(() => parseLyric(props.lyrics));

const keyLabel = computed(() => {
    if (!props.keyName) return '';
    const scale = props.keyScale === 'minor'
        ? '小调'
        : props.keyScale === 'major'
            ? '大调'
            : props.keyScale;
    return `${props.keyName} ${scale}`.trim();
});

function formatMetric(value, unit) {
    const number = Number(value);
    return Number.isFinite(number) ? `${number.toFixed(1)} ${unit}` : '';
}

const loudnessLabel = computed(() => formatMetric(props.integratedLoudness, 'LUFS'));
const loudnessRangeLabel = computed(() => formatMetric(props.loudnessRange, 'LU'));

watch(() => props.song?.picUrl, () => {
    coverError.value = false;
});

function onCoverError() {
    coverError.value = true;
}

function sanitizeFilename(name) {
    return String(name || '')
        .replace(/[<>:"/\\|?*\u0000-\u001f]/g, '')
        .trim()
        .replace(/[. ]+$/g, '');
}

function coverExtension(blob) {
    const type = (blob.type || '').toLowerCase();
    if (type.includes('png')) return 'png';
    if (type.includes('webp')) return 'webp';
    if (type.includes('gif')) return 'gif';
    return 'jpg';
}

async function downloadCover() {
    const url = coverDownloadUrl.value;
    if (!url || coverDownloading.value) return;

    coverDownloading.value = true;
    try {
        const response = await fetch(url);
        if (!response.ok) {
            throw new Error('封面下载失败，请重试');
        }

        const blob = await response.blob();
        const base = sanitizeFilename(
            [props.song.name, props.song.artists].filter(Boolean).join(' - ')
        ) || 'cover';
        const objectUrl = URL.createObjectURL(blob);
        const link = document.createElement('a');

        link.href = objectUrl;
        link.download = `${base} 封面.${coverExtension(blob)}`;
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(objectUrl);
    } catch (e) {
        alert(e.message || '封面下载失败，请重试');
    } finally {
        coverDownloading.value = false;
    }
}
</script>

<template>
    <aside data-song-detail="true"
           class="flex min-w-0 flex-col"
           aria-label="歌曲详情">
        <div class="flex shrink-0 items-center justify-between border-b border-app-border pb-3 dark:border-app-border-dark max-lg:sticky max-lg:top-0 max-lg:z-10 max-lg:-mx-5 max-lg:bg-app-surface max-lg:px-5 max-lg:pb-3 max-lg:pt-4 dark:max-lg:bg-app-surface-dark">
            <h2 class="text-base font-semibold text-app-text dark:text-app-text-dark">歌曲详情</h2>
            <button type="button"
                    class="flex size-8 items-center justify-center rounded-full text-app-muted transition-colors hover:bg-app-surface-2 hover:text-app-text dark:text-app-muted-dark dark:hover:bg-app-surface-2-dark dark:hover:text-app-text-dark"
                    aria-label="关闭歌曲详情" @click="$emit('close')">
                <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
                    <path d="M6 6l12 12M18 6 6 18"></path>
                </svg>
            </button>
        </div>

        <div class="relative mt-4 aspect-square w-full shrink-0 overflow-hidden rounded-xl bg-app-border dark:bg-app-border-dark">
            <img v-if="coverUrl && !coverError" :src="coverUrl" alt=""
                 class="h-full w-full object-cover" @error="onCoverError">
            <button v-if="coverUrl && !coverError" type="button"
                    data-action="download-cover"
                    class="absolute bottom-2 right-2 flex size-[54px] items-center justify-center rounded-full bg-brand text-white shadow-sm transition-colors hover:bg-brand-strong focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-default disabled:opacity-60 dark:bg-brand-dark dark:hover:bg-brand"
                    title="下载封面"
                    :aria-label="coverDownloading ? '封面下载中' : '下载封面'"
                    :disabled="coverDownloading"
                    @click.stop="downloadCover">
                <span v-if="coverDownloading"
                      class="inline-block size-6 animate-spin rounded-full border-2 border-white/35 border-t-white"></span>
                <svg v-else viewBox="0 0 24 24" width="27" height="27" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                    <path d="M12 4v11"></path>
                    <path d="m7 12 5 5 5-5"></path>
                    <path d="M5 20h14"></path>
                </svg>
            </button>
        </div>

        <h3 class="mt-4 shrink-0 break-words text-xl font-semibold text-app-text dark:text-app-text-dark">
            <span>{{ song.name || '' }}</span>
            <span v-if="aliasText" class="font-normal text-app-muted dark:text-app-muted-dark"> ({{ aliasText }})</span>
        </h3>

        <dl class="mt-3 shrink-0 space-y-2 text-sm">
            <div class="flex gap-2">
                <dt class="shrink-0 text-app-muted dark:text-app-muted-dark">歌手</dt>
                <dd class="min-w-0 break-words text-app-text dark:text-app-text-dark">{{ song.artists || '未知歌手' }}</dd>
            </div>
            <div class="flex gap-2">
                <dt class="shrink-0 text-app-muted dark:text-app-muted-dark">专辑</dt>
                <dd class="min-w-0 break-words text-app-text dark:text-app-text-dark">{{ song.album || '未知专辑' }}</dd>
            </div>
            <div class="flex gap-2">
                <dt class="shrink-0 text-app-muted dark:text-app-muted-dark">BPM</dt>
                <dd class="min-w-0 break-words text-app-text dark:text-app-text-dark">
                    <span v-if="bpmLoading" class="inline-flex items-center gap-1.5 text-app-muted dark:text-app-muted-dark">
                        <span class="inline-block size-3 animate-spin rounded-full border-2 border-brand/25 border-t-brand dark:border-brand-dark/25 dark:border-t-brand-dark"></span>
                        分析中…
                    </span>
                    <span v-else-if="bpm !== null && bpm !== undefined">
                        <template v-if="originalBpm !== null && originalBpm !== undefined && originalBpm !== bpm">
                            {{ originalBpm }} <span class="text-app-muted dark:text-app-muted-dark">≈</span> {{ bpm }}
                        </template>
                        <template v-else>{{ bpm }}</template>
                    </span>
                    <span v-else class="text-app-muted dark:text-app-muted-dark" :title="bpmError || 'BPM 分析失败'">—</span>
                </dd>
            </div>
            <div class="flex gap-2">
                <dt class="shrink-0 text-app-muted dark:text-app-muted-dark">调性</dt>
                <dd class="min-w-0 break-words text-app-text dark:text-app-text-dark">
                    <span v-if="bpmLoading" class="inline-flex items-center gap-1.5 text-app-muted dark:text-app-muted-dark">
                        <span class="inline-block size-3 animate-spin rounded-full border-2 border-brand/25 border-t-brand dark:border-brand-dark/25 dark:border-t-brand-dark"></span>
                        分析中…
                    </span>
                    <span v-else-if="keyLabel">{{ keyLabel }}</span>
                    <span v-else class="text-app-muted dark:text-app-muted-dark">—</span>
                </dd>
            </div>
            <div class="flex gap-2">
                <dt class="shrink-0 text-app-muted dark:text-app-muted-dark">响度</dt>
                <dd class="min-w-0 break-words text-app-text dark:text-app-text-dark">
                    <span v-if="bpmLoading" class="inline-flex items-center gap-1.5 text-app-muted dark:text-app-muted-dark">
                        <span class="inline-block size-3 animate-spin rounded-full border-2 border-brand/25 border-t-brand dark:border-brand-dark/25 dark:border-t-brand-dark"></span>
                        分析中…
                    </span>
                    <span v-else-if="loudnessLabel">{{ loudnessLabel }}</span>
                    <span v-else class="text-app-muted dark:text-app-muted-dark">—</span>
                </dd>
            </div>
            <div class="flex gap-2">
                <dt class="shrink-0 text-app-muted dark:text-app-muted-dark">动态范围</dt>
                <dd class="min-w-0 break-words text-app-text dark:text-app-text-dark">
                    <span v-if="bpmLoading" class="inline-flex items-center gap-1.5 text-app-muted dark:text-app-muted-dark">
                        <span class="inline-block size-3 animate-spin rounded-full border-2 border-brand/25 border-t-brand dark:border-brand-dark/25 dark:border-t-brand-dark"></span>
                        分析中…
                    </span>
                    <span v-else-if="loudnessRangeLabel">{{ loudnessRangeLabel }}</span>
                    <span v-else class="text-app-muted dark:text-app-muted-dark">—</span>
                </dd>
            </div>
        </dl>

        <div class="mt-5 shrink-0 border-t border-app-border pt-4 dark:border-app-border-dark">
            <h4 class="text-sm font-semibold text-app-text dark:text-app-text-dark">歌词</h4>

            <div v-if="loading" class="flex items-center gap-2 py-6 text-sm text-app-muted dark:text-app-muted-dark">
                <span class="inline-block size-4 animate-spin rounded-full border-2 border-brand/25 border-t-brand dark:border-brand-dark/25 dark:border-t-brand-dark"></span>
                <span>歌词加载中…</span>
            </div>

            <div v-else-if="lyricLines.length" class="mt-3 text-[13px] leading-6 text-app-text dark:text-app-text-dark">
                <p v-for="(line, index) in lyricLines" :key="index" class="whitespace-pre-wrap break-words">{{ line }}</p>
            </div>

            <p v-else class="py-6 text-sm text-app-muted dark:text-app-muted-dark">{{ error || '暂无歌词' }}</p>
        </div>
    </aside>
</template>
