<script setup>
defineProps({
    text: { type: String, default: '' },
    loading: { type: Boolean, default: false }
});
</script>

<template>
    <div class="flex items-center justify-center gap-2 py-14 text-sm text-app-muted dark:text-app-muted-dark">
        <span v-if="loading"
              class="inline-block size-4 animate-spin rounded-full border-2 border-brand/25 border-t-brand dark:border-brand-dark/25 dark:border-t-brand-dark"></span>
        <span>{{ text }}</span>
    </div>
</template>
