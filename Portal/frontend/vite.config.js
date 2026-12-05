import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 开发期代理到 FastAPI 后端 (8760); 生产期前端构建后由后端单进程托管
export default defineConfig({
  plugins: [vue()],
  build: {
    rollupOptions: {
      output: {
        // three.js 单独拆 chunk (~500KB): 应用代码改动不必让用户重新下载
        manualChunks: { three: ['three'] },
      },
    },
  },
  server: {
    port: 5175,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8760', changeOrigin: true },
      '/media': { target: 'http://127.0.0.1:8760', changeOrigin: true },
      '/pdf': { target: 'http://127.0.0.1:8760', changeOrigin: true },
    },
  },
})
