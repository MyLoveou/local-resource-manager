import {
  attachDesktopWindow,
  hideOnLogin,
  registerDesktopBehavior,
  showDesktopWindow,
} from './infrastructure/desktopBehavior'
import { registerVault } from './infrastructure/vaultIpc'
import { t } from './i18n'
import { app, BrowserWindow, Menu, ipcMain, dialog } from 'electron'
import { basename, isAbsolute, join } from 'path'
import { cpSync, existsSync, mkdirSync, readFileSync } from 'fs'
import { restartServices, startServices, stopServices } from './infrastructure/services/index'
import { registerShellOpenIpc } from './infrastructure/shellOpen'
import { registerThemeCssIpc } from './infrastructure/themeCss'
import { initUpdater, registerUpdateIpc } from './infrastructure/services/update'
import { initMainLog, log } from './log'
import { loadDataRoot, saveDataRoot } from './infrastructure/store/dataLocation'
import {
  bootstrapFile,
  clearRootFile,
  getAppRoot,
  initAppRoot,
  readRootFile,
  writeRootFile,
} from './infrastructure/store/appRoot'
import { UI_STATE_ENTRIES } from './infrastructure/store/appRootLayout'

/** 打包态固定 userData 为 ASCII 目录（不随中文 productName 漂移，便于备份与脚本） */
const defaultUserData = app.isPackaged
  ? join(app.getPath('appData'), 'local-resource-manager')
  : app.getPath('userData')
if (app.isPackaged) {
  app.setPath('userData', defaultUserData)
}

/**
 * 统一根目录：指针在默认 userData，读过之后把 userData/sessionData 指到 <root>/cache。
 * 必须早于 initMainLog 与任何 userData 使用。
 */
initAppRoot(defaultUserData)

/** 尽早初始化，否则启动失败写不进日志，渲染进程也无法用 electron-log */
initMainLog()
const BACKEND_FAILED = {
  level: 'error' as const,
  title: t('failedToStartBackendService' /* i18n: 后端服务启动失败 */),
  description: t('checkTheLogs' /* i18n: 请查看日志 */),
  duration: 0,
}
const BACKEND_STOPPED = {
  level: 'error' as const,
  title: t('backendServiceStopped' /* i18n: 后端服务已停止 */),
  description: t('checkTheLogsThenReopenThe' /* i18n: 请查看日志后重新打开应用 */),
  duration: 0,
}
function broadcastNotify(payload: typeof BACKEND_FAILED): void {
  for (const win of BrowserWindow.getAllWindows()) {
    const send = (): void => {
      win.webContents.send('app:notify', payload)
    }
    if (win.webContents.isLoading()) win.webContents.once('did-finish-load', send)
    else send()
  }
}
interface AppRootState {
  root: string | null
  dataRoot: string | null
  bootstrapFile: string
}

/** 已启用返回根目录；以指针文件为准，这样启用/关闭后不必等重启就能刷新 UI */
function appRootState(): AppRootState {
  const root = readRootFile()
  return {
    root,
    dataRoot: root ?? loadDataRoot(),
    bootstrapFile: bootstrapFile(),
  }
}

/** 界面状态（主题、最近搜索、浏览会话）best-effort 复制到新缓存目录 */
function copyUiState(fromUserData: string, cacheDir: string): void {
  if (fromUserData === cacheDir) return
  for (const name of UI_STATE_ENTRIES) {
    const source = join(fromUserData, name)
    if (!existsSync(source)) continue
    try {
      cpSync(source, join(cacheDir, name), {
        recursive: true,
        force: true,
      })
    } catch (err) {
      log.warn('[main] ui state copy skipped', name, err)
    }
  }
}
function enableAppRoot(value: unknown):
  | {
      ok: true
    }
  | {
      ok: false
      message: string
    } {
  if (typeof value !== 'string' || !value.trim() || !isAbsolute(value.trim())) {
    return {
      ok: false,
      message: t('dataDirectoryMustBeAnAbsolute' /* i18n: 数据目录必须是绝对路径 */),
    }
  }
  const root = value.trim().replace(/[\\/]+$/, '')
  if (readRootFile() === root)
    return {
      ok: true,
    }
  if (!existsSync(join(root, 'library.db'))) {
    return {
      ok: false,
      message: t(
        'noLibraryDbInThisDirectory' /* i18n: 该目录下没有 library.db，请先把数据迁移到这里再启用 */,
      ),
    }
  }
  try {
    mkdirSync(join(root, 'logs'), {
      recursive: true,
    })
    mkdirSync(join(root, 'cache'), {
      recursive: true,
    })
    copyUiState(app.getPath('userData'), join(root, 'cache'))
    writeRootFile(root)
    saveDataRoot(root)
    log.info('[main] app root enabled', root)
    return {
      ok: true,
    }
  } catch (err) {
    log.error('[main] failed to enable app root', err)
    return {
      ok: false,
      message: err instanceof Error ? err.message : String(err),
    }
  }
}
function registerDialogIpc(): void {
  ipcMain.handle(
    'dialog:selectFiles',
    async (
      _event,
      filters?: {
        name: string
        extensions: string[]
      }[],
    ): Promise<string[]> => {
      const options: Electron.OpenDialogOptions = {
        properties: ['openFile', 'multiSelections'],
        filters: filters && filters.length > 0 ? filters : undefined,
      }
      const win = BrowserWindow.getFocusedWindow() ?? BrowserWindow.getAllWindows()[0]
      const result = win
        ? await dialog.showOpenDialog(win, options)
        : await dialog.showOpenDialog(options)
      if (result.canceled) return []
      return result.filePaths
    },
  )
  ipcMain.handle(
    'dialog:selectImage',
    async (): Promise<{
      name: string
      dataBase64: string
    } | null> => {
      const options: Electron.OpenDialogOptions = {
        properties: ['openFile'],
        filters: [
          {
            name: 'Images',
            extensions: ['jpg', 'jpeg', 'png', 'webp', 'bmp', 'gif'],
          },
        ],
      }
      const win = BrowserWindow.getFocusedWindow() ?? BrowserWindow.getAllWindows()[0]
      const result = win
        ? await dialog.showOpenDialog(win, options)
        : await dialog.showOpenDialog(options)
      if (result.canceled || result.filePaths.length === 0) return null
      const path = result.filePaths[0]
      const data = readFileSync(path)
      if (data.length > 32 * 1024 * 1024) {
        throw new Error(t('fileExceeds32MbAndCannot' /* i18n: 文件超过 32 MB，无法导入 */))
      }
      return {
        name: basename(path),
        dataBase64: data.toString('base64'),
      }
    },
  )
  ipcMain.handle('dialog:selectDirectory', async (): Promise<string | null> => {
    const options: Electron.OpenDialogOptions = {
      properties: ['openDirectory'],
    }
    const win = BrowserWindow.getFocusedWindow() ?? BrowserWindow.getAllWindows()[0]
    const result = win
      ? await dialog.showOpenDialog(win, options)
      : await dialog.showOpenDialog(options)
    if (result.canceled || result.filePaths.length === 0) return null
    return result.filePaths[0]
  })
  ipcMain.handle('app:relaunch', (): void => {
    app.relaunch()
    app.exit(0)
  })
  // 数据目录迁移：后端复制完数据后由渲染进程把新位置写进 userData，重启后生效
  ipcMain.handle(
    'app:set-data-root',
    (
      _event,
      root: unknown,
    ):
      | {
          ok: true
        }
      | {
          ok: false
          message: string
        } => {
      if (typeof root !== 'string' || !root.trim() || !isAbsolute(root.trim())) {
        return {
          ok: false,
          message: t('dataDirectoryMustBeAnAbsolute' /* i18n: 数据目录必须是绝对路径 */),
        }
      }
      try {
        saveDataRoot(root.trim())
        log.info('[main] data root set', root.trim())
        return {
          ok: true,
        }
      } catch (err) {
        log.error('[main] failed to save data root', err)
        return {
          ok: false,
          message: err instanceof Error ? err.message : String(err),
        }
      }
    },
  )
  // 统一根目录：把日志与缓存也收进数据目录（root.json 指针），重启后生效
  ipcMain.handle('app:get-app-root', (): AppRootState => appRootState())
  ipcMain.handle('app:enable-app-root', (_event, root: unknown) => enableAppRoot(root))
  ipcMain.handle(
    'app:disable-app-root',
    ():
      | {
          ok: true
        }
      | {
          ok: false
          message: string
        } => {
      try {
        clearRootFile()
        log.info('[main] app root disabled')
        return {
          ok: true,
        }
      } catch (err) {
        log.error('[main] failed to disable app root', err)
        return {
          ok: false,
          message: err instanceof Error ? err.message : String(err),
        }
      }
    },
  )
  ipcMain.handle(
    'app:restart-backend',
    async (): Promise<{
      url: string
      token: string
      changed: boolean
    }> => {
      log.info('[main] restarting backend…')
      const previousUrl = backendUrl
      const previousToken = backendToken
      const backend = await restartServices()
      backendUrl = backend.baseURL
      backendToken = backend.token
      const changed = backendUrl !== previousUrl || backendToken !== previousToken
      if (changed) {
        // 端口或 token 变了，渲染进程手里的地址失效：重开窗口让它拿到新参数
        for (const win of BrowserWindow.getAllWindows()) win.destroy()
        createWindow()
      }
      log.info('[main] backend restarted', backendUrl, changed ? '(new address)' : '')
      return {
        url: backendUrl,
        token: backendToken,
        changed,
      }
    },
  )
}

/**
 * Electron 主进程（UI 层外壳）。
 * 职责：窗口生命周期、加载渲染进程、进程编排（拉起抓取/下载服务）。
 */
let backendUrl = 'http://127.0.0.1:8000'
let backendToken = ''

function createReaderWindow(id: number): void {
  const win = new BrowserWindow({
    width: 900,
    height: 760,
    minWidth: 560,
    minHeight: 420,
    title: 'Reader',
    webPreferences: {
      preload: join(__dirname, '../preload/index.js'),
      sandbox: false,
      contextIsolation: true,
      additionalArguments: [`--backend-url=${backendUrl}`, `--backend-token=${backendToken}`],
    },
  })
  const hash = `#/read/${id}?reader=1`
  if (process.env['ELECTRON_RENDERER_URL']) {
    void win.loadURL(`${process.env['ELECTRON_RENDERER_URL']}${hash}`)
  } else {
    void win.loadFile(join(__dirname, '../renderer/index.html'), { hash: `/read/${id}?reader=1` })
  }
}

function registerReaderIpc(): void {
  ipcMain.handle('app:open-reader', (_event, id: number) => {
    if (typeof id === 'number' && Number.isFinite(id)) createReaderWindow(id)
  })
}

let lockVault: (() => void) | undefined
function createWindow(): void {
  const win = new BrowserWindow({
    show: !hideOnLogin(),
    width: 1280,
    height: 800,
    minWidth: 960,
    minHeight: 600,
    title: 'Source Manager',
    webPreferences: {
      preload: join(__dirname, '../preload/index.js'),
      sandbox: false,
      contextIsolation: true,
      // 通过命令行参数把后端地址/token 传给 preload（比 process.env 可靠）
      additionalArguments: [`--backend-url=${backendUrl}`, `--backend-token=${backendToken}`],
    },
  })
  if (process.env['ELECTRON_DEVTOOLS'] === '1') {
    win.webContents.openDevTools()
  }
  // 隐藏顶部菜单栏
  attachDesktopWindow(win)
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }))
  win.webContents.on('will-navigate', (event) => event.preventDefault())
  win.on('hide', () => lockVault?.())
  win.on('closed', () => lockVault?.())
  win.webContents.on('did-start-navigation', (_event, _url, inPlace, mainFrame) => {
    if (mainFrame && !inPlace) lockVault?.()
  })
  Menu.setApplicationMenu(null)
  if (process.env['ELECTRON_RENDERER_URL']) {
    win.loadURL(process.env['ELECTRON_RENDERER_URL'])
  } else {
    win.loadFile(join(__dirname, '../renderer/index.html'))
  }
}
const primaryInstance = !app.isPackaged || app.requestSingleInstanceLock()
if (!primaryInstance) app.quit()
else app.on('second-instance', showDesktopWindow)
app.whenReady().then(async () => {
  if (!primaryInstance) return
  registerDesktopBehavior()
  lockVault = registerVault()
  registerDialogIpc()
  registerShellOpenIpc()
  registerReaderIpc()
  registerThemeCssIpc()
  registerUpdateIpc()
  // 统一根目录或迁移位置上的库文件不见了（拔盘、目录被删）：宁可停下，也不要在
  // 新位置静默建一个空库，让用户以为数据丢了。
  const dataRoot = getAppRoot() ?? loadDataRoot()
  if (dataRoot && !existsSync(join(dataRoot, 'library.db'))) {
    const missing = join(dataRoot, 'library.db')
    log.error('[main] data root has no library.db', missing)
    dialog.showErrorBox(
      t('dataDirectoryUnavailable' /* i18n: 数据目录不可用 */),
      t(
        'name1NotFoundMakeSureThe' /* i18n: 找不到 {name1}。\n请确认磁盘已挂载；或修改 {name2} 后重新打开。 */,
        {
          name1: missing,
          name2: bootstrapFile(),
        },
      ),
    )
    app.quit()
    return
  }
  try {
    log.info('[main] data root', dataRoot ?? '(default)')
    log.info('[main] starting backend…')
    const backend = await startServices()
    backendUrl = backend.baseURL
    backendToken = backend.token
    log.info('[main] backend ready', backend.baseURL)
    backend.watchExit(() => {
      log.error('[main] backend exited unexpectedly')
      broadcastNotify(BACKEND_STOPPED)
    })
    createWindow()
    initUpdater()
  } catch (err) {
    log.error('[main] failed to start', err)
    createWindow()
    initUpdater()
    broadcastNotify(BACKEND_FAILED)
  }
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow()
  })
  app.on('will-quit', () => {
    log.info('[main] stopping services')
    void stopServices()
  })
})
app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit()
})
