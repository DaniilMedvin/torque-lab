import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  // Относительные пути: сборка работает и в подпапке, например на GitHub Pages
  base: './',
  plugins: [react()],
})
