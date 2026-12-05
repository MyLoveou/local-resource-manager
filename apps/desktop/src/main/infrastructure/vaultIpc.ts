import { BrowserWindow, dialog, ipcMain, powerMonitor } from 'electron'
import { writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { getBootstrapDir } from './store/appRoot'
import { PrivateVault } from './store/privateVault'

export function registerVault() {
  const vault = new PrivateVault(join(getBootstrapDir(), 'private-vault'))
  let timer: ReturnType<typeof setTimeout> | undefined
  const lock = () => {
    clearTimeout(timer)
    vault.lock()
    for (const win of BrowserWindow.getAllWindows()) win.webContents.send('vault:locked')
  }
  const touch = () => {
    clearTimeout(timer)
    timer = setTimeout(lock, 5 * 60_000)
  }
  powerMonitor.on('lock-screen', lock)
  powerMonitor.on('suspend', lock)
  ipcMain.handle('vault:state', () => vault.state())
  ipcMain.handle('vault:lock', lock)
  ipcMain.handle('vault:unlock', async (_event, password: string, create: boolean) => {
    try {
      await vault.unlock(password, create === true)
      touch()
      return true
    } catch {
      return false
    }
  })
  ipcMain.handle('vault:list', async () => {
    touch()
    return vault.entries()
  })
  ipcMain.handle('vault:import', async (event) => {
    const win = BrowserWindow.fromWebContents(event.sender)
    if (!win || (await vault.state()) !== 'open') return
    const { filePaths, canceled } = await dialog.showOpenDialog(win, {
      properties: ['openFile', 'multiSelections', 'dontAddToRecent'],
    })
    if (canceled) return
    for (const path of filePaths) {
      await vault.importFile(path)
      touch()
    }
  })
  ipcMain.handle('vault:export', async (event, id: string) => {
    const win = BrowserWindow.fromWebContents(event.sender)
    if (!win) return
    const item = (await vault.entries()).find((row) => row.id === id)
    if (!item) return
    const { filePath, canceled } = await dialog.showSaveDialog(win, {
      defaultPath: item.name,
      properties: ['showOverwriteConfirmation', 'dontAddToRecent'],
    })
    if (canceled || !filePath) return
    const bytes = await vault.exportBytes(id)
    try {
      await writeFile(filePath, bytes)
      touch()
    } finally {
      bytes.fill(0)
    }
  })
  ipcMain.handle('vault:remove', (_event, id: string) => vault.remove(id))
  return lock
}
