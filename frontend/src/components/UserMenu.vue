<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { createLoginQr, fetchAuthStatus, logoutAccount, pollLoginQr } from '../api';

const loggedIn = ref(false);
const profile = ref(null);
const statusLoading = ref(true);
const modalOpen = ref(false);
const qrImage = ref('');
const qrStatus = ref('waiting');
const error = ref('');
const menuOpen = ref(false);
const logoutLoading = ref(false);
const menuError = ref('');
const avatarError = ref(false);
const rootEl = ref(null);

let pollTimer = null;
let pollSeq = 0;

const avatarUrl = computed(() => {
    const url = profile.value?.avatarUrl || '';
    return url.replace(/^http:\/\//, 'https://');
});

const displayName = computed(() => profile.value?.nickname || '网易云用户');

const vipLabel = computed(() => {
    const type = Number(profile.value?.vipType || 0);
    const level = Number(profile.value?.vipLevel || 0);
    return type > 0 || level > 0 ? '黑胶VIP' : '无会员';
});

const statusText = computed(() => {
    if (error.value) return error.value;
    if (qrStatus.value === 'scanned') return '已扫码，请在手机上确认登录';
    if (qrStatus.value === 'expired') return '二维码已过期';
    if (!qrImage.value) return '正在生成二维码…';
    return '等待扫码…';
});

watch(avatarUrl, () => {
    avatarError.value = false;
});

function stopPolling() {
    pollSeq += 1;
    if (pollTimer) {
        clearTimeout(pollTimer);
        pollTimer = null;
    }
}

async function loadStatus() {
    statusLoading.value = true;
    try {
        const data = await fetchAuthStatus();
        loggedIn.value = !!data.logged_in;
        profile.value = data.profile || null;
        if (!loggedIn.value) {
            menuOpen.value = false;
        }
    } catch (e) {
        loggedIn.value = false;
        profile.value = null;
    } finally {
        statusLoading.value = false;
    }
}

function schedulePoll(seq) {
    pollTimer = setTimeout(() => pollLogin(seq), 2000);
}

async function pollLogin(seq) {
    if (seq !== pollSeq) return;

    try {
        const data = await pollLoginQr();
        if (seq !== pollSeq) return;

        qrStatus.value = data.status || 'waiting';

        if (data.status === 'success') {
            loggedIn.value = true;
            profile.value = data.profile || null;
            stopPolling();
            closeModal();
            return;
        }

        if (data.status === 'expired') {
            error.value = '二维码已过期，请刷新后重试';
            stopPolling();
            return;
        }

        schedulePoll(seq);
    } catch (e) {
        if (seq !== pollSeq) return;
        error.value = e.message || '登录状态检查失败';
        qrStatus.value = 'error';
        stopPolling();
    }
}

async function refreshQr() {
    stopPolling();
    const seq = pollSeq;

    qrImage.value = '';
    qrStatus.value = 'waiting';
    error.value = '';

    try {
        const data = await createLoginQr();
        if (seq !== pollSeq) return;

        qrImage.value = data.qr_image || '';
        if (!qrImage.value) {
            throw new Error('二维码生成失败');
        }
        schedulePoll(seq);
    } catch (e) {
        if (seq !== pollSeq) return;
        error.value = e.message || '二维码生成失败';
        qrStatus.value = 'error';
        stopPolling();
    }
}

function openLogin() {
    modalOpen.value = true;
    refreshQr();
}

function closeModal() {
    modalOpen.value = false;
    stopPolling();
}

async function handleMainClick() {
    if (statusLoading.value) return;

    if (loggedIn.value) {
        menuOpen.value = !menuOpen.value;
        menuError.value = '';
        return;
    }

    openLogin();
}

async function handleLogout() {
    if (logoutLoading.value) return;

    logoutLoading.value = true;
    menuError.value = '';
    try {
        await logoutAccount();
        loggedIn.value = false;
        profile.value = null;
        menuOpen.value = false;
    } catch (e) {
        menuError.value = e.message || '退出登录失败';
    } finally {
        logoutLoading.value = false;
    }
}

function onDocumentClick(event) {
    if (menuOpen.value && rootEl.value && !rootEl.value.contains(event.target)) {
        menuOpen.value = false;
    }
}

onMounted(() => {
    loadStatus();
    document.addEventListener('click', onDocumentClick);
});

onBeforeUnmount(() => {
    stopPolling();
    document.removeEventListener('click', onDocumentClick);
});
</script>

<template>
    <div ref="rootEl" class="relative z-30">
        <div class="flex items-center gap-2">
            <button type="button"
                    class="flex h-10 max-w-[180px] items-center gap-2 rounded-full border border-app-border bg-app-surface px-2.5 text-sm font-medium text-app-text transition-colors hover:border-app-border-strong dark:border-app-border-dark dark:bg-app-surface-dark dark:text-app-text-dark dark:hover:border-app-border-strong-dark max-sm:h-9 max-sm:px-2"
                    :disabled="statusLoading"
                    aria-haspopup="menu"
                    :aria-expanded="menuOpen"
                    @click="handleMainClick">
                <img v-if="loggedIn && avatarUrl && !avatarError" :src="avatarUrl" alt=""
                     class="size-7 shrink-0 rounded-full object-cover"
                     @error="avatarError = true">
                <span v-else
                      class="flex size-7 shrink-0 items-center justify-center rounded-full bg-app-surface-2 text-app-muted dark:bg-app-surface-2-dark dark:text-app-muted-dark">
                    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
                        <circle cx="12" cy="8" r="3.5"></circle>
                        <path d="M5 20c.8-3.2 3.2-5 7-5s6.2 1.8 7 5"></path>
                    </svg>
                </span>
                <span class="truncate">{{ loggedIn ? displayName : '登录' }}</span>
            </button>

            <span v-if="loggedIn"
                  class="shrink-0 whitespace-nowrap text-sm"
                  :class="vipLabel === '黑胶VIP' ? 'text-brand dark:text-brand-dark' : 'text-app-muted dark:text-app-muted-dark'">
                {{ vipLabel }}
            </span>
        </div>

        <div v-if="loggedIn && menuOpen"
             class="absolute left-0 top-full z-40 mt-2 w-40 overflow-hidden rounded-xl border border-app-border bg-app-surface dark:border-app-border-dark dark:bg-app-surface-dark"
             role="menu">
            <button type="button"
                    class="flex w-full items-center px-3.5 py-2.5 text-left text-sm text-brand transition-colors hover:bg-app-hover disabled:opacity-60 dark:text-brand-dark dark:hover:bg-app-hover-dark"
                    :disabled="logoutLoading"
                    role="menuitem"
                    @click="handleLogout">
                {{ logoutLoading ? '正在退出…' : '退出登录' }}
            </button>
            <p v-if="menuError" class="px-3.5 pb-2 text-xs text-brand dark:text-brand-dark">{{ menuError }}</p>
        </div>

        <Teleport to="body">
            <div v-if="modalOpen"
                 class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 px-4 py-6"
                 role="dialog" aria-modal="true" aria-labelledby="login-title"
                 @click.self="closeModal">
                <div class="w-full max-w-[360px] rounded-2xl border border-app-border bg-app-surface p-5 dark:border-app-border-dark dark:bg-app-surface-dark">
                    <div class="flex items-center justify-between">
                        <h2 id="login-title" class="text-base font-semibold text-app-text dark:text-app-text-dark">扫码登录</h2>
                        <button type="button"
                                class="flex size-8 items-center justify-center rounded-full text-app-muted transition-colors hover:bg-app-surface-2 hover:text-app-text dark:text-app-muted-dark dark:hover:bg-app-surface-2-dark dark:hover:text-app-text-dark"
                                aria-label="关闭登录窗口" @click="closeModal">
                            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
                                <path d="M6 6l12 12M18 6 6 18"></path>
                            </svg>
                        </button>
                    </div>

                    <p class="mt-2 text-sm text-app-muted dark:text-app-muted-dark">
                        使用网易云音乐 App 扫描下方二维码
                    </p>

                    <div class="mt-4 flex aspect-square w-full items-center justify-center rounded-xl bg-white p-3">
                        <img v-if="qrImage" :src="qrImage" alt="网易云音乐登录二维码" class="h-full w-full">
                        <span v-else class="inline-block size-7 animate-spin rounded-full border-2 border-app-border border-t-brand dark:border-app-border-dark dark:border-t-brand-dark"></span>
                    </div>

                    <p class="mt-3 min-h-5 text-center text-sm"
                       :class="error ? 'text-brand dark:text-brand-dark' : 'text-app-muted dark:text-app-muted-dark'"
                       aria-live="polite">
                        {{ statusText }}
                    </p>

                    <button v-if="error || qrStatus === 'expired'" type="button"
                            class="mt-3 h-10 w-full rounded-full bg-brand text-sm font-semibold text-white transition-colors hover:bg-brand-strong dark:bg-brand-dark dark:hover:bg-brand"
                            @click="refreshQr">
                        刷新二维码
                    </button>

                    <p class="mt-3 text-center text-xs text-app-muted dark:text-app-muted-dark">
                        登录后即可使用当前账号的音质权限
                    </p>
                </div>
            </div>
        </Teleport>
    </div>
</template>
