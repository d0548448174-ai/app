import { defineConfig } from 'vite';

export default defineConfig({
  // Relative asset paths work both inside Capacitor's offline Android WebView and GitHub Pages.
  base: './',
  build: {
    outDir: 'dist',
    emptyOutDir: true
  }
});
