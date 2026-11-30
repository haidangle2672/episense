import { defineConfig } from 'astro/config';
import react from '@astrojs/react';
import sitemap from '@astrojs/sitemap';

export default defineConfig({
  site: 'https://episense.io.vn',
  integrations: [
    react(),
    sitemap({ filter: (page) => !page.includes('/dashboard') && !page.includes('/dang-nhap') && !page.includes('/404') }),
  ],
  vite: {
    server: { proxy: { '/api': { target: 'https://episense.io.vn', changeOrigin: true } } },
  },
});