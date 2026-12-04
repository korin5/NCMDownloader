import { fileURLToPath, URL } from 'node:url';
import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';

const frontendRoot = fileURLToPath(new URL('./frontend', import.meta.url));
const outDir = fileURLToPath(new URL('./static/dist', import.meta.url));

export default defineConfig(({ command }) => ({
  root: frontendRoot,
  base: command === 'build' ? '/static/dist/' : '/',
  plugins: [vue()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:5000',
      '/Search': 'http://127.0.0.1:5000',
      '/Song_V1': 'http://127.0.0.1:5000',
      '/Download': 'http://127.0.0.1:5000'
    },
    allowedHosts: [
      '.163d.cc.cd'
    ]
  },
  build: {
    outDir,
    emptyOutDir: true,
    cssCodeSplit: false,
    rollupOptions: {
      input: fileURLToPath(new URL('./frontend/src/main.js', import.meta.url)),
      output: {
        entryFileNames: 'assets/app.js',
        chunkFileNames: 'assets/[name].js',
        assetFileNames: (assetInfo) => {
          const names = assetInfo.names ?? (assetInfo.name ? [assetInfo.name] : []);
          return (names[0] || '').endsWith('.css')
            ? 'assets/app.css'
            : 'assets/[name][extname]';
        }
      }
    }
  }
}));
