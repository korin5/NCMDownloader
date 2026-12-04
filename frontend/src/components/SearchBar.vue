<script setup>
import { nextTick, ref } from 'vue';

const props = defineProps({
    modelValue: { type: String, default: '' },
    loading: { type: Boolean, default: false }
});

const emit = defineEmits(['update:modelValue', 'search']);
const inputEl = ref(null);

function onInput(event) {
    emit('update:modelValue', event.target.value);
}

function clearKeyword() {
    emit('update:modelValue', '');
    nextTick(() => inputEl.value?.focus());
}

function submit() {
    if (props.loading) return;

    const keyword = props.modelValue.trim();
    if (!keyword) {
        inputEl.value?.focus();
        return;
    }
    emit('search', keyword);
}

function onKeydown(event) {
    if (event.key === 'Escape') {
        emit('update:modelValue', '');
    }
}
</script>

<template>
    <div id="searchBar"
         class="py-[18px] pb-3.5 max-sm:py-3 max-sm:pb-2.5">
        <form id="search-form" role="search" autocomplete="off"
              class="mx-auto flex max-w-[640px] items-center gap-1.5 rounded-full border border-app-border bg-app-surface py-1.5 pl-4 pr-1.5 transition-colors hover:border-app-border-strong focus-within:border-brand dark:border-app-border-dark dark:bg-app-surface-dark dark:hover:border-app-border-strong-dark dark:focus-within:border-brand-dark max-sm:gap-1 max-sm:py-[5px] max-sm:pl-[13px] max-sm:pr-[5px]"
              @submit.prevent="submit">
            <span class="flex shrink-0 text-app-muted dark:text-app-muted-dark" aria-hidden="true">
                <svg class="h-4 w-4 sm:h-[18px] sm:w-[18px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
                    <circle cx="11" cy="11" r="7"></circle>
                    <path d="m20 20-3.2-3.2"></path>
                </svg>
            </span>

            <input ref="inputEl" type="search" id="keyword"
                   :value="modelValue"
                   class="h-11 min-w-0 flex-1 appearance-none bg-transparent px-2.5 text-base text-app-text outline-none placeholder:text-app-placeholder [&::-webkit-search-cancel-button]:appearance-none dark:text-app-text-dark dark:placeholder:text-app-placeholder-dark max-sm:h-10 max-sm:text-[15px]"
                   placeholder="搜索歌曲、歌手、专辑…" aria-label="搜索歌曲" spellcheck="false" autocapitalize="off"
                   @input="onInput" @keydown="onKeydown">

            <button v-if="modelValue" type="button" id="clear-btn"
                    class="flex size-7 shrink-0 items-center justify-center rounded-full bg-app-surface-2 text-app-muted transition-colors hover:bg-app-surface-3 hover:text-app-text dark:bg-app-surface-2-dark dark:text-app-muted-dark dark:hover:bg-app-surface-3-dark dark:hover:text-app-text-dark"
                    aria-label="清空搜索" @click="clearKeyword">
                <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
                    <path d="M6 6l12 12M18 6 6 18"></path>
                </svg>
            </button>

            <button type="submit" id="search-btn" :disabled="loading"
                    class="h-11 shrink-0 rounded-full bg-brand px-6 text-[15px] font-semibold text-white transition-colors hover:bg-brand-strong focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[3px] focus-visible:outline-brand disabled:opacity-60 dark:bg-brand-dark dark:hover:bg-brand max-sm:h-10 max-sm:px-[18px] max-sm:text-sm">
                {{ loading ? '搜索中' : '搜索' }}
            </button>
        </form>
    </div>
</template>
