import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          const path=id.replaceAll('\\\\','/')
          if(path.includes('/node_modules/claygl/')) return 'claygl'
          if(path.includes('/node_modules/echarts-gl/')) return 'echarts-gl'
          if(path.includes('/node_modules/echarts/')) return 'echarts-core'
          if(path.includes('/node_modules/react')) return 'react-vendor'
        }
      }
    }
  }
})

