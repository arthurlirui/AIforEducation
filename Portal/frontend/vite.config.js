import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

// 开发期代理到 FastAPI 后端 (8760); 生产期前端构建后由后端单进程托管
// (history 路由的深链接直刷由后端 SPA fallback 回 index.html)
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@artrealm': fileURLToPath(new URL('../../ArtRealm3D/frontend/src', import.meta.url)),
    },
  },
  test: { environment: 'jsdom', include: ['tests/unit/**/*.test.js'] },
  build: {
    rollupOptions: {
      output: {
        // 大依赖单独拆 chunk: 应用代码改动不必让用户重新下载
        manualChunks: {
          three: ['three'],
          vendor: ['vue', 'vue-router', 'pinia', 'vue-i18n', 'axios'],
        },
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
