/**
 * 主窗口创建与页面装载（尺寸、安全配置保持不变）。
 * 启动加载页与正式 UI 复用同一个窗口对象；加载页路径通过 showOnFirstPaint
 * 等到第一帧再显示，避免先亮出一个空白窗口。
 */
import { BrowserWindow, Menu } from 'electron'
import { join } from 'path'
import { attachDesktopWindow, hideOnLogin } from './desktopBehavior'

export interface MainWindowOptions {
  backendUrl: string
  backendToken: string
  /** 先隐藏，等加载页画出第一帧再显示（冷启动加载页用） */
  showOnFirstPaint?: boolean
}

export function createMainWindow(options: MainWindowOptions): BrowserWindow {
  const { backendUrl, backendToken, showOnFirstPaint = false } = options
  const win = new BrowserWindow({
    show: showOnFirstPaint ? false : !hideOnLogin(),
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
  Menu.setApplicationMenu(null)
  if (showOnFirstPaint && !hideOnLogin()) {
    win.once('ready-to-show', () => {
      if (!win.isDestroyed()) win.show()
    })
  }
  return win
}

/** 把正式 UI 装进已有窗口（或加载页就绪后在同一个窗口里切换） */
export function loadRenderer(win: BrowserWindow): void {
  if (process.env['ELECTRON_RENDERER_URL']) {
    void win.loadURL(process.env['ELECTRON_RENDERER_URL'])
  } else {
    void win.loadFile(join(__dirname, '../renderer/index.html'))
  }
}
