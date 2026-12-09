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
    // Mặc định đọc và GHI dữ liệu production; đặt API_PROXY để trỏ vào api chạy trên máy dev
    server: { proxy: { '/api': { target: process.env.API_PROXY ?? 'https://episense.io.vn', changeOrigin: true } } },
  },
});