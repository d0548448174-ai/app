import { defineConfig } from 'vite';

export default defineConfig({
  base: '/app/yeshiva-run/',
  build: {
    outDir: 'dist',
    emptyOutDir: true
  }
});
