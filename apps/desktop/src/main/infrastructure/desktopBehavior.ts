import { app, BrowserWindow, ipcMain, Menu, Tray } from 'electron'
import { readFileSync, renameSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { t } from '../i18n'
import { log } from '../log'
import { getBootstrapDir } from './store/appRoot'

let tray: Tray | undefined
let quitting = false
let closeToTray = false
const startupArg = '--login-start'
const supported = process.platform === 'win32'
const loginOptions = () => ({ path: process.execPath, args: [startupArg] })
const preferencesPath = () => join(getBootstrapDir(), 'desktop-behavior.json')
export function prepareDesktopQuit() {
  quitting = true
}
export function showDesktopWindow() {
  const win = BrowserWindow.getAllWindows()[0]
  if (!win) return
  if (win.isMinimized()) win.restore()
  win.show()
  win.focus()
}
export function attachDesktopWindow(win: BrowserWindow) {
  win.on('close', (event) => {
    if (tray && closeToTray && !quitting) {
      event.preventDefault()
      win.hide()
    }
  })
}
export function hideOnLogin() {
  return !!tray && closeToTray && process.argv.includes(startupArg)
}
export function registerDesktopBehavior() {
  try {
    closeToTray = JSON.parse(readFileSync(preferencesPath(), 'utf8')).closeToTray === true
  } catch {
    /* default for new profiles */
  }
  if (supported) {
    try {
      const path = app.isPackaged
        ? join(process.resourcesPath, 'tray-icon.png')
        : join(__dirname, '../../build/icon.png')
      tray = new Tray(path)
      tray.setToolTip('Source Manager')
      tray.setContextMenu(
        Menu.buildFromTemplate([
          { label: t('trayShow' /* i18n: 打开主窗口 */), click: showDesktopWindow },
          { type: 'separator' },
          { label: t('trayQuit' /* i18n: 退出应用 */), click: () => app.quit() },
        ]),
      )
      tray.on('click', showDesktopWindow)
    } catch (e) {
      tray?.destroy()
      tray = undefined
      log.warn('[desktop] tray unavailable', e)
    }
  }
  const state = () => ({
    trayAvailable: !!tray,
    closeToTray: !!tray && closeToTray,
    loginAvailable: supported && app.isPackaged,
    openAtLogin:
      supported && app.isPackaged && app.getLoginItemSettings(loginOptions()).openAtLogin,
  })
  ipcMain.handle('desktop:state', state)
  ipcMain.handle('desktop:set', (_event, option: unknown, enabled: unknown) => {
    if (typeof enabled !== 'boolean') throw new Error('Invalid desktop setting')
    if (option === 'openAtLogin' && state().loginAvailable) {
      app.setLoginItemSettings({ ...loginOptions(), openAtLogin: enabled })
    } else if (option === 'closeToTray' && tray) {
      const path = preferencesPath()
      writeFileSync(path + '.tmp', JSON.stringify({ closeToTray: enabled }))
      renameSync(path + '.tmp', path)
      closeToTray = enabled
    } else throw new Error('Unsupported desktop setting')
    return state()
  })
  app.on('before-quit', prepareDesktopQuit)
  app.on('will-quit', () => tray?.destroy())
}
