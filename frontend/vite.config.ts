import { fileURLToPath, URL } from 'node:url';

import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { VitePWA } from 'vite-plugin-pwa';
import { defineConfig } from 'vitest/config';

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      // The update is applied only when the user accepts it (see src/main.tsx and
      // components/layout/PwaUpdateNotice.tsx): an automatic reload could wipe a form being filled.
      registerType: 'prompt',
      injectRegister: false,
      includeAssets: ['favicon.svg', 'favicon.ico', 'apple-touch-icon-180x180.png'],
      manifest: {
        id: '/',
        name: 'WASSEL CARE',
        short_name: 'Wassel Care',
        description:
          'Prototype de navigation et de coordination des soins (HackNHeal 2026). Pas un dispositif médical. Urgence : 190 (SAMU).',
        lang: 'fr',
        dir: 'ltr',
        theme_color: '#0A3D40',
        background_color: '#FFFFFF',
        display: 'standalone',
        orientation: 'any',
        start_url: '/',
        scope: '/',
        categories: ['medical', 'health'],
        icons: [
          { src: 'pwa-192x192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
          { src: 'pwa-512x512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
          {
            src: 'maskable-icon-512x512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'maskable',
          },
        ],
      },
      workbox: {
        // Precache the application shell only (code, styles, icons, Latin font files).
        globPatterns: ['**/*.{js,css,html,svg,png,ico,webmanifest}', 'assets/inter-latin*.woff2'],
        navigateFallback: '/index.html',
        // Never answer API URLs (including /api/docs) with the cached shell.
        navigateFallbackDenylist: [/^\/api(?:\/|$)/],
        // Medical data stays online-only: no runtime caching of any request, /api included.
        runtimeCaching: [],
        cleanupOutdatedCaches: true,
      },
      devOptions: { enabled: false },
    }),
  ],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: {
    port: 5173,
    proxy: {
      // VITE_API_TARGET lets several dev servers talk to different local backends (default :8000).
      '/api': {
        target: process.env.VITE_API_TARGET ?? 'http://localhost:8000',
        changeOrigin: false,
        xfwd: true,
      },
    },
  },
  // `vite preview` reuses server.proxy, so the built app can talk to the local backend too.
  preview: { port: 4173 },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    // Generous: the dev machine is slow under load (Defender, local LLM on the GPU).
    testTimeout: 20_000,
    include: ['src/**/*.{test,spec}.{ts,tsx}'],
    css: false,
    restoreMocks: true,
    unstubEnvs: true,
    unstubGlobals: true,
  },
});
