import {
  exportSettings,
  exportSettingsWithPassphrase,
  importSettings,
  patchConsumeSettings,
  patchNetworkSettings,
  patchParseSettings,
  patchScrapeSettings,
  patchSystemSettings,
  patchWatchSettings,
  type ChannelSetting,
  type SettingsExport,
  type SettingsImportBody,
  type SettingsView,
} from '@/infrastructure/http/settings'

export type {
  ChannelMode,
  ChannelSetting,
  SettingsExport,
  SettingsView,
} from '@/infrastructure/http/settings'

export type ScrapeSettingsPatch = Parameters<typeof patchScrapeSettings>[0]
export type ConsumeSettingsPatch = Parameters<typeof patchConsumeSettings>[0]
export type WatchSettingsPatch = Parameters<typeof patchWatchSettings>[0]
export type NetworkSettingsPatch = Parameters<typeof patchNetworkSettings>[0]

export function saveScrapeSettings(patch: ScrapeSettingsPatch): Promise<SettingsView> {
  return patchScrapeSettings(patch)
}

export function saveConsumeSettings(
  channels: Record<string, ChannelSetting>,
): Promise<SettingsView> {
  return patchConsumeSettings({ channels })
}

export function saveWatchSettings(
  dirs: Record<string, string[]>,
  excludes?: string[],
): Promise<SettingsView> {
  return patchWatchSettings({ dirs, excludes })
}

export function saveNetworkSettings(patch: NetworkSettingsPatch): Promise<SettingsView> {
  return patchNetworkSettings(patch)
}

export function saveParseSettings(
  patch: Parameters<typeof patchParseSettings>[0],
): Promise<SettingsView> {
  return patchParseSettings(patch)
}

export function saveGameBackupSettings(patch: {
  gameBackupKeep: number
  gameBackupIntervalMinutes: number
}): Promise<SettingsView> {
  return patchSystemSettings(patch)
}

export function downloadSettingsExport(): Promise<SettingsExport> {
  return exportSettings()
}

export function downloadSettingsExportWithSecrets(passphrase: string): Promise<SettingsExport> {
  return exportSettingsWithPassphrase(passphrase)
}

export function uploadSettingsImport(file: SettingsImportBody): Promise<SettingsView> {
  return importSettings(file)
}
