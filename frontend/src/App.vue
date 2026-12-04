<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import SearchBar from './components/SearchBar.vue';
import SongDetailPanel from './components/SongDetailPanel.vue';
import SongItem from './components/SongItem.vue';
import StateRow from './components/StateRow.vue';
import ThemeToggle from './components/ThemeToggle.vue';
import UserMenu from './components/UserMenu.vue';
import { fetchLyrics, searchSongs } from './api';
import { useBpm } from './composables/useBpm';
import { useDownloader } from './composables/useDownloader';
import { usePlayer } from './composables/usePlayer';

const LIMIT = 50;

const keyword = ref('');
const songs = ref([]);
const isSearching = ref(false);
const hasSearched = ref(false);
const error = ref('');
const selectedSong = ref(null);
const lyrics = ref('');
const lyricsLoading = ref(false);
const lyricsError = ref('');
const isCompact = ref(false);
let compactMedia = null;
let lyricsSeq = 0;

const {
    state: playerState,
    progress: playerProgress,
    toggle: togglePlay,
    seek,
    stop: stopPlayer
} = usePlayer();

const { state: downloadState, download } = useDownloader();
const { state: bpmState, analyze: analyzeBpm, reset: resetBpm } = useBpm();

let searchSeq = 0;

const resultsClass = computed(() => (
    hasSearched.value ? 'pb-12 pt-1.5' : 'hidden pb-12 pt-1.5'
));

const isDetailOverlay = computed(() => !!selectedSong.value && isCompact.value);

watch(isDetailOverlay, (open) => {
    document.body.style.overflow = open ? 'hidden' : '';
});

function onCompactChange(event) {
    isCompact.value = event.matches;
}

function closeSongDetail() {
    lyricsSeq++;
    selectedSong.value = null;
    lyrics.value = '';
    lyricsError.value = '';
    lyricsLoading.value = false;
    resetBpm();
}

async function openSongDetail(song) {
    selectedSong.value = song;
    lyrics.value = '';
    lyricsError.value = '';
    lyricsLoading.value = true;
    analyzeBpm(song);

    const seq = ++lyricsSeq;
    try {
        const result = await fetchLyrics(song.id);
        if (seq !== lyricsSeq) return;
        lyrics.value = result.lyric || '';
    } catch (e) {
        if (seq !== lyricsSeq) return;
        lyricsError.value = e.message || '歌词加载失败';
    } finally {
        if (seq === lyricsSeq) {
            lyricsLoading.value = false;
        }
    }
}

function onKeydown(event) {
    if (event.key === 'Escape' && selectedSong.value) {
        closeSongDetail();
    }
}

async function runSearch(value) {
    const searchKeyword = String(value || '').trim();
    if (!searchKeyword) return;

    keyword.value = searchKeyword;
    const seq = ++searchSeq;

    isSearching.value = true;
    hasSearched.value = true;
    error.value = '';
    songs.value = [];
    stopPlayer();
    closeSongDetail();
    window.scrollTo({ top: 0, behavior: 'smooth' });

    try {
        const result = await searchSongs(searchKeyword, LIMIT);
        if (seq !== searchSeq) return;

        songs.value = result;
        if (!result.length) {
            error.value = '未找到相关歌曲';
        }
    } catch (e) {
        if (seq !== searchSeq) return;
        error.value = e.message || '搜索失败，请重试';
    } finally {
        if (seq === searchSeq) {
            isSearching.value = false;
        }
    }
}

onMounted(() => {
    compactMedia = window.matchMedia('(max-width: 1023px)');
    isCompact.value = compactMedia.matches;
    compactMedia.addEventListener('change', onCompactChange);

    window.addEventListener('keydown', onKeydown);
});

onBeforeUnmount(() => {
    compactMedia?.removeEventListener('change', onCompactChange);
    document.body.style.overflow = '';
    window.removeEventListener('keydown', onKeydown);
});
</script>

<template>
    <div class="mx-auto w-full max-w-[1240px] px-5 max-sm:px-3.5">
        <div class="flex h-14 items-center justify-between max-sm:h-12">
            <UserMenu />
            <ThemeToggle />
        </div>

        <div id="zone"
             :data-searching="hasSearched ? 'true' : 'false'"
             class="pt-[calc(50vh-101px)] transition-[padding-top] duration-[450ms] ease-[cubic-bezier(.22,.61,.36,1)] max-sm:pt-[calc(50vh-86px)] data-[searching=true]:pt-0">
            <SearchBar v-model="keyword"
                       :loading="isSearching"
                       @search="runSearch" />

            <div class="flex w-full items-start justify-center gap-6 max-lg:flex-col max-lg:items-center max-lg:gap-0">
                <div id="results" :class="[resultsClass, 'w-full max-w-[800px] min-w-0 flex-1']">
                    <StateRow v-if="isSearching" text="搜索中…" loading />
                    <StateRow v-else-if="error" :text="error" />
                    <template v-else>
                        <SongItem v-for="(song, index) in songs"
                                  :key="song.id"
                                  :song="song"
                                  :index="index"
                                  :active="playerState.currentSongId === song.id"
                                  :playing="playerState.currentSongId === song.id && playerState.playing"
                                  :loading="playerState.loadingId === song.id"
                                  :progress="playerState.currentSongId === song.id ? playerProgress : 0"
                                  :downloading="downloadState.keys"
                                  @play="togglePlay(song)"
                                  @seek="seek"
                                  @download="download(song, $event)"
                                  @select="openSongDetail(song)" />
                    </template>
                </div>

                <div v-if="selectedSong"
                     class="hidden w-px self-stretch bg-app-border dark:bg-app-border-dark lg:block"></div>

                <SongDetailPanel v-if="selectedSong"
                                 class="w-full max-lg:fixed max-lg:inset-0 max-lg:z-40 max-lg:max-w-none max-lg:overflow-y-auto max-lg:overscroll-contain max-lg:bg-app-surface max-lg:px-5 max-lg:pb-8 max-lg:pt-0 dark:max-lg:bg-app-surface-dark lg:mt-0 lg:w-[400px] lg:shrink-0"
                                 :song="selectedSong"
                                 :lyrics="lyrics"
                                 :loading="lyricsLoading"
                                 :error="lyricsError"
                                 :bpm="bpmState.bpm"
                                 :original-bpm="bpmState.originalBpm"
                                 :key-name="bpmState.key"
                                 :key-scale="bpmState.keyScale"
                                 :integrated-loudness="bpmState.integratedLoudness"
                                 :loudness-range="bpmState.loudnessRange"
                                 :bpm-loading="bpmState.loading"
                                 :bpm-error="bpmState.error"
                                 @close="closeSongDetail" />
            </div>
        </div>
    </div>
</template>
