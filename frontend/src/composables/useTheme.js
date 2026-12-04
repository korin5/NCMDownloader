import { ref } from 'vue';

const THEME_KEY = 'netease-theme';
const root = document.documentElement;
const isDark = ref(root.classList.contains('dark'));
const mediaDark = window.matchMedia('(prefers-color-scheme: dark)');

function applyTheme(dark) {
    root.classList.toggle('dark', dark);
    isDark.value = dark;
}

function toggleTheme() {
    const dark = !isDark.value;
    applyTheme(dark);
    try {
        localStorage.setItem(THEME_KEY, dark ? 'dark' : 'light');
    } catch (e) {
        // 忽略隐私模式下的存储异常
    }
}

if (typeof mediaDark.addEventListener === 'function') {
    mediaDark.addEventListener('change', (event) => {
        let saved = null;
        try {
            saved = localStorage.getItem(THEME_KEY);
        } catch (e) {
            // 忽略
        }
        if (!saved) {
            applyTheme(event.matches);
        }
    });
}

export function useTheme() {
    return { isDark, toggleTheme };
}
