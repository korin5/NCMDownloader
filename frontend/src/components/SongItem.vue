<script setup>
import { computed, ref } from 'vue';
import { QUALITY_LABEL } from '../qualities';
import { getAliasText } from '../song';
import SongProgress from './SongProgress.vue';

const props = defineProps({
    song: { type: Object, required: true },
    index: { type: Number, default: 0 },
    active: { type: Boolean, default: false },
    playing: { type: Boolean, default: false },
    loading: { type: Boolean, default: false },
    progress: { type: Number, default: 0 },
    downloading: { type: Object, default: () => ({}) }
});

const emit = defineEmits(['play', 'seek', 'download', 'select']);
const coverError = ref(false);

const coverUrl = computed(() => {
    return props.song.picUrl ? props.song.picUrl.replace(/^http:\/\//, 'https://') : '';
});

const artistText = computed(() => {
    return (props.song.artists || '未知歌手') + (props.song.album ? ' - ' + props.song.album : '');
});

const aliasText = computed(() => getAliasText(props.song));

const qualities = computed(() => {
    const list = Array.isArray(props.song.qualities) && props.song.qualities.length
        ? props.song.qualities
        : (props.song.play_quality ? [props.song.play_quality] : []);
    return list.filter((level) => QUALITY_LABEL[level]);
});

const animationDelay = computed(() => `${Math.min(props.index, 12) * 18}ms`);

function isDownloading(level) {
    return !!(props.downloading && props.downloading[`${props.song.id}:${level}`]);
}

function onCoverError() {
    coverError.value = true;
}
</script>

<template>
    <div class="song-item group relative flex flex-wrap items-center gap-3.5 rounded-[10px] px-2.5 pb-4 pt-2.5 transition-colors hover:bg-app-hover dark:hover:bg-app-hover-dark animate-fade-up"
         :class="{ playing }" :data-id="song.id" :style="{ animationDelay }"
         @click="emit('select')">
        <div class="relative size-[65px] shrink-0 overflow-hidden rounded-lg bg-app-border dark:bg-app-border-dark max-sm:size-[58px]">
            <img v-if="coverUrl && !coverError" :src="coverUrl"
                 class="block h-full w-full object-cover" alt="" loading="lazy"
                 @error="onCoverError">

            <button type="button" data-action="play"
                    class="absolute inset-0 flex items-center justify-center bg-black/40 text-white opacity-0 transition-opacity group-hover:opacity-100 focus-visible:opacity-100 [@media(hover:none)]:opacity-100 [@media(hover:none)]:bg-black/30"
                    :aria-label="loading ? '加载中' : (playing ? '暂停' : '播放')"
                    @click.stop="emit('play')">
                <span v-if="loading" data-spinner
                      class="size-4 animate-spin rounded-full border-2 border-white/35 border-t-white"></span>
                <span v-else data-icon class="flex">
                    <svg data-icon-play :class="{ hidden: playing }" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
                        <path fill="currentColor" d="M8 5v14l11-7z"></path>
                    </svg>
                    <svg data-icon-pause :class="{ hidden: !playing }" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
                        <path fill="currentColor" d="M6 5h4v14H6zM14 5h4v14h-4z"></path>
                    </svg>
                </span>
            </button>
        </div>

        <div class="min-w-0 flex-1 basis-[200px]">
            <div data-field="name" class="truncate text-[15px] font-semibold text-app-text dark:text-app-text-dark">
                <span>{{ song.name || '' }}</span>
                <span v-if="aliasText" class="font-normal text-app-muted dark:text-app-muted-dark"> ({{ aliasText }})</span>
            </div>
            <div data-field="artist" class="mt-0.5 truncate text-[13px] text-app-muted dark:text-app-muted-dark">{{ artistText }}</div>
        </div>

        <div v-if="qualities.length" data-slot="qualities"
             class="ml-auto flex max-w-[62%] flex-wrap justify-end gap-1.5 max-sm:ml-[72px] max-sm:basis-full max-sm:max-w-full max-sm:justify-start">
            <button v-for="level in qualities" :key="level" type="button"
                    class="song-quality inline-flex h-[30px] shrink-0 items-center justify-center rounded-full px-3.5 text-xs font-semibold leading-none tracking-[.2px] transition-[filter] hover:brightness-95 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-default disabled:opacity-60 bg-quality-gray text-white dark:bg-quality-gray-dark data-[quality=lossless]:bg-quality-red dark:data-[quality=lossless]:bg-quality-red-dark"
                    :data-quality="level" :disabled="isDownloading(level)" title="下载"
                    @click.stop="emit('download', level)">
                {{ isDownloading(level) ? '下载中…' : QUALITY_LABEL[level] }}
            </button>
        </div>

        <SongProgress v-if="active" :progress="progress" @seek="$emit('seek', $event)" />
    </div>
</template>
