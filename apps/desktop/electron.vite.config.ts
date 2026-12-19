import { defineConfig, externalizeDepsPlugin } from 'electron-vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'
import type { Plugin } from 'vite'

// 有些 AI / 自动化终端会带 ELECTRON_RUN_AS_NODE=1 启动命令：
// Electron 会退化为纯 Node，require('electron') 只返回可执行文件路径，
// 主进程一加载就挂在 electron.app.getVersion() 上（TypeError: undefined）。
// 这里清掉只影响 electron-vite 后续拉起的 Electron，不改变调用方的外部环境。
delete process.env.ELECTRON_RUN_AS_NODE

const videoJsElements = new Set(['video-player', 'video-skin', 'mux-video'])

/**
 * manualChunks 只能作为函数传入，而 electron-vite 用 mergeConfig 合并渲染进程配置会丢弃函数值，
 * 因此放到插件的 config 钩子里注入（此时 input 已由 electron-vite 预设插件填好）。
 */
function rendererVendorChunks(): Plugin {
  return {
    name: 'renderer-vendor-chunks',
    apply: 'build',
    config(config) {
      const rollupOptions = ((config.build ??= {}).rollupOptions ??= {})
      const output = rollupOptions.output
      if (Array.isArray(output)) return undefined
      rollupOptions.output = { ...output, manualChunks: (id: string) => rendererVendorChunk(id) }
      return undefined
    },
  }
}

/**
 * 渲染进程 vendor 拆分：把 node_modules 里的第三方包按族拆成独立 chunk，入口只留应用代码。
 * 行为不变，只影响打包切分；三维 / 电子书 / 地图等重依赖因此只在对应页面打开时才加载。
 * 注意：naive-ui 与 video.js 不在此列——它们可被入口直接引用，单独分组会把懒加载的
 * 按组件 chunk 合并进首屏（实测首屏 +540 kB），交回 rolldown 默认切分更省。
 */
const VENDOR_GROUPS: Array<[chunk: string, matches: (pkg: string) => boolean]> = [
  [
    'vendor-vue',
    (pkg) =>
      pkg === 'vue' ||
      pkg.startsWith('@vue/') ||
      pkg === 'vue-router' ||
      pkg === 'pinia' ||
      pkg === 'pinia-plugin-persistedstate' ||
      pkg === 'vue-i18n' ||
      pkg.startsWith('@intlify/'),
  ],
  ['vendor-icons', (pkg) => pkg.startsWith('@iconify')],
  ['vendor-three', (pkg) => pkg === 'three' || pkg.startsWith('@google/model-viewer')],
  ['vendor-epub', (pkg) => pkg === 'epubjs'],
  ['vendor-map', (pkg) => pkg === 'leaflet' || pkg === 'leaflet.markercluster'],
  ['vendor-time', (pkg) => pkg === 'dayjs' || pkg === 'city-timezones'],
]

function rendererVendorChunk(id: string): string | undefined {
  const marker = 'node_modules/'
  const index = id.lastIndexOf(marker)
  if (index < 0) return undefined
  const segments = id.slice(index + marker.length).split('/')
  const pkg = segments[0].startsWith('@') ? `${segments[0]}/${segments[1]}` : segments[0]
  for (const [chunk, matches] of VENDOR_GROUPS) {
    if (matches(pkg)) return chunk
  }
  // 其余依赖交回 rolldown 默认切分：避免把只在懒加载页面里用的包并进首屏 chunk
  return undefined
}

export default defineConfig({
  main: {
    plugins: [externalizeDepsPlugin()],
  },
  preload: {
    // sandbox: true 的 preload 不能 require node_modules：把 electron-log 的 preload 桥
    // 打进产物（它只依赖 electron），产物里仅保留 Electron 允许的 require('electron')。
    plugins: [externalizeDepsPlugin({ exclude: ['electron-log'] })],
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
      rendererVendorChunks(),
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
