import { defineConfig, externalizeDepsPlugin } from 'electron-vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'

// 有些 AI / 自动化终端会带 ELECTRON_RUN_AS_NODE=1 启动命令：
// Electron 会退化为纯 Node，require('electron') 只返回可执行文件路径，
// 主进程一加载就挂在 electron.app.getVersion() 上（TypeError: undefined）。
// 这里清掉只影响 electron-vite 后续拉起的 Electron，不改变调用方的外部环境。
delete process.env.ELECTRON_RUN_AS_NODE

const videoJsElements = new Set(['video-player', 'video-skin', 'mux-video'])

export default defineConfig({
  main: {
    plugins: [externalizeDepsPlugin()],
  },
  preload: {
    plugins: [externalizeDepsPlugin()],
  },
  renderer: {
    resolve: {
      alias: {
        '@': resolve(__dirname, 'src/renderer/src'),
        '@ui': resolve(__dirname, 'src/renderer/src/ui'),
        '@application': resolve(__dirname, 'src/renderer/src/application'),
        '@domain': resolve(__dirname, 'src/renderer/src/domain'),
        '@infrastructure': resolve(__dirname, 'src/renderer/src/infrastructure'),
      },
    },
    plugins: [
      vue({
        template: {
          compilerOptions: {
            isCustomElement: (tag) => videoJsElements.has(tag) || tag === 'model-viewer',
          },
        },
      }),
    ],
    css: {
      preprocessorOptions: {
        less: {
          javascriptEnabled: true,
        },
      },
    },
  },
})
