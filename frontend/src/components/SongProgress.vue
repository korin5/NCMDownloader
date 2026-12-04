<script setup>
import { ref } from 'vue';

const props = defineProps({
    progress: { type: Number, default: 0 }
});

const emit = defineEmits(['seek']);
const trackEl = ref(null);
let dragging = false;

function ratioFromEvent(event) {
    const rect = trackEl.value?.getBoundingClientRect();
    if (!rect || !rect.width) return 0;
    return Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width));
}

function onPointerDown(event) {
    event.preventDefault();
    dragging = true;
    try {
        event.currentTarget.setPointerCapture?.(event.pointerId);
    } catch (e) {
        // 忽略不支持指针捕获的环境
    }
    emit('seek', ratioFromEvent(event));
}

function onPointerMove(event) {
    if (dragging) {
        emit('seek', ratioFromEvent(event));
    }
}

function endDrag() {
    dragging = false;
}

function stopClick(event) {
    event.stopPropagation();
}
</script>

<template>
    <div data-progress="true" data-active="true"
         class="absolute inset-x-2.5 bottom-0 flex h-4 cursor-pointer items-end pb-1 touch-none opacity-0 transition-opacity data-[active=true]:opacity-100"
         @click="stopClick" @pointerdown="onPointerDown" @pointermove="onPointerMove"
         @pointerup="endDrag" @pointercancel="endDrag">
        <div ref="trackEl" data-progress-track class="relative h-1.5 w-full rounded-full bg-brand/20 dark:bg-brand-dark/20">
            <div data-progress-fill="true"
                 class="relative h-full rounded-full bg-brand dark:bg-brand-dark"
                 :style="{ width: props.progress + '%' }">
                <span class="absolute right-0 top-1/2 size-3 -translate-y-1/2 translate-x-1/2 rounded-full border-2 border-white bg-brand dark:border-app-surface-dark dark:bg-brand-dark"></span>
            </div>
        </div>
    </div>
</template>
