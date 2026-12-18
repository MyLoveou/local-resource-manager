import { contextBridge, ipcRenderer } from 'electron'
/** 在 contextIsolation 下把 __electronLog 桥到渲染进程，配合主进程 log.initialize() */
import 'electron-log/preload'

/**
 * preload：渲染进程与主进程的安全桥。
 * backend 地址/token 由主进程通过 additionalArguments 注入（比 process.env 可靠）。
 */

/** 从 process.argv 读取主进程注入的 `--name=value` 参数 */
function readArg(name: string): string | undefined {
  const prefix = `--${name}=`
  const arg = process.argv.find((a) => a.startsWith(prefix))
  return arg?.slice(prefix.length)
}

type AppNotifyPayload = {
  level: 'success' | 'info' | 'warning' | 'error'
  title: string
  description?: string
  duration?: number
}

type UpdateStatus = {
  phase:
    | 'idle'
    | 'checking'
    | 'available'
    | 'downloading'
    | 'downloaded'
    | 'up-to-date'
    | 'error'
    | 'unsupported'
  currentVersion: string
  version?: string
  releaseNotes?: string
  percent?: number
  transferred?: number
  total?: number
  bytesPerSecond?: number
  message?: string
}

let pendingNotify: AppNotifyPayload | null = null
let handlerRef: ((payload: AppNotifyPayload) => void) | null = null

ipcRenderer.on('app:notify', (_event, payload: AppNotifyPayload) => {
  pendingNotify = payload
  handlerRef?.(payload)
})

type DesktopSettings = {
  trayAvailable: boolean
  closeToTray: boolean
  loginAvailable: boolean
  openAtLogin: boolean
}

/**
 * 当前后端连接信息。
 * 主窗口先显示启动加载页、后端就绪后才加载正式 UI：创建窗口时注入的
 * additionalArguments 还是占位地址，所以以主进程的当前值为准（同步 IPC
 * 在 preload 里完成，渲染进程模块顶层读取 window.electron.backend 时已就绪）。
 */
function backendConnection(): { baseUrl: string; token: string } {
  try {
    const current = ipcRenderer.sendSync('app:get-backend-connection') as
      { baseUrl?: unknown; token?: unknown } | undefined
    if (current && typeof current.baseUrl === 'string' && current.baseUrl) {
      return {
        baseUrl: current.baseUrl,
        token: typeof current.token === 'string' ? current.token : '',
      }
    }
  } catch {
    // 处理器未注册时退回旧的命令行参数 / 环境变量路径
  }
  return {
    baseUrl: readArg('backend-url') ?? process.env.BACKEND_URL ?? 'http://127.0.0.1:8000',
    token: readArg('backend-token') ?? process.env.BACKEND_TOKEN ?? '',
  }
}

const connection = backendConnection()

const api = {
  desktop: {
    state: (): Promise<DesktopSettings> => ipcRenderer.invoke('desktop:state'),
    set: (option: 'closeToTray' | 'openAtLogin', enabled: boolean): Promise<DesktopSettings> =>
      ipcRenderer.invoke('desktop:set', option, enabled),
  },
  platform: process.platform,
  versions: {
    electron: process.versions.electron,
    chrome: process.versions.chrome,
    node: process.versions.node,
  },
  backend: {
    baseUrl: connection.baseUrl,
    token: connection.token,
  },
  startup: {
    /** 启动加载页的重试按钮：让主进程重新拉起后端（仅失败态生效） */
    retry: (): Promise<boolean> => ipcRenderer.invoke('app:startup-retry'),
  },
  selectFiles: (filters?: { name: string; extensions: string[] }[]): Promise<string[]> =>
    ipcRenderer.invoke('dialog:selectFiles', filters),
  selectImageFile: (): Promise<{ name: string; dataBase64: string } | null> =>
    ipcRenderer.invoke('dialog:selectImage'),
  selectDirectory: (): Promise<string | null> => ipcRenderer.invoke('dialog:selectDirectory'),
  openReaderWindow: (id: number): Promise<void> => ipcRenderer.invoke('app:open-reader', id),
  relaunch: (): Promise<void> => ipcRenderer.invoke('app:relaunch'),
  setDataRoot: (root: string): Promise<{ ok: true } | { ok: false; message: string }> =>
    ipcRenderer.invoke('app:set-data-root', root),
  getAppRoot: (): Promise<{
    root: string | null
    dataRoot: string | null
    bootstrapFile: string
  }> => ipcRenderer.invoke('app:get-app-root'),
  enableAppRoot: (root: string): Promise<{ ok: true } | { ok: false; message: string }> =>
    ipcRenderer.invoke('app:enable-app-root', root),
  disableAppRoot: (): Promise<{ ok: true } | { ok: false; message: string }> =>
    ipcRenderer.invoke('app:disable-app-root'),
  restartBackend: (): Promise<{ url: string; token: string; changed: boolean }> =>
    ipcRenderer.invoke('app:restart-backend'),
  showItemInFolder: (
    path: string,
  ): Promise<{ ok: true; canceled?: boolean } | { ok: false; message: string }> =>
    ipcRenderer.invoke('shell:showItemInFolder', { path }),
  openPath: (
    path: string,
  ): Promise<{ ok: true; canceled?: boolean } | { ok: false; message: string }> =>
    ipcRenderer.invoke('shell:openPath', { path }),
  openWith: (
    path: string,
  ): Promise<{ ok: true; canceled?: boolean } | { ok: false; message: string }> =>
    ipcRenderer.invoke('shell:openWith', { path }),
  openAny: (
    path: string,
  ): Promise<{ ok: true; canceled?: boolean } | { ok: false; message: string }> =>
    ipcRenderer.invoke('shell:openAny', { path }),
  openExternal: (
    url: string,
  ): Promise<{ ok: true; canceled?: boolean } | { ok: false; message: string }> =>
    ipcRenderer.invoke('shell:openExternal', { url }),
  runCommand: (payload: {
    template: string
    path: string
  }): Promise<{ ok: true } | { ok: false; message: string }> =>
    ipcRenderer.invoke('shell:runCommand', payload),
  selectThemeCss: (): Promise<string | null> => ipcRenderer.invoke('dialog:selectThemeCss'),
  readThemeCss: (
    path: string,
  ): Promise<{ ok: true; css: string } | { ok: false; message: string }> =>
    ipcRenderer.invoke('theme:readCss', path),
  onAppNotify: (
    handler: (payload: {
      level: 'success' | 'info' | 'warning' | 'error'
      title: string
      description?: string
      duration?: number
    }) => void,
  ): void => {
    handlerRef = handler
    if (pendingNotify) handler(pendingNotify)
  },
  update: {
    getState: (): Promise<UpdateStatus> => ipcRenderer.invoke('update:get-state'),
    check: (): Promise<UpdateStatus> => ipcRenderer.invoke('update:check'),
    download: (): Promise<UpdateStatus> => ipcRenderer.invoke('update:download'),
    install: (): void => {
      void ipcRenderer.invoke('update:install')
    },
    onStatus: (handler: (status: UpdateStatus) => void): (() => void) => {
      const listener = (_event: unknown, status: UpdateStatus): void => handler(status)
      ipcRenderer.on('update:status', listener)
      return () => ipcRenderer.removeListener('update:status', listener)
    },
  },
}

contextBridge.exposeInMainWorld('electron', api)

export type ElectronApi = typeof api
