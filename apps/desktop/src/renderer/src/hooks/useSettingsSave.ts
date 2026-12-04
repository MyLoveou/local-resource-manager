import {
  patchConsumeSettings,
  patchScrapeSettings,
  patchWatchSettings,
  type ChannelSetting,
  type SettingsView,
} from '@/infrastructure/http/settings'

export type { ChannelMode, ChannelSetting, SettingsView } from '@/infrastructure/http/settings'

export type ScrapeSettingsPatch = Parameters<typeof patchScrapeSettings>[0]
export type ConsumeSettingsPatch = Parameters<typeof patchConsumeSettings>[0]
export type WatchSettingsPatch = Parameters<typeof patchWatchSettings>[0]

export function saveScrapeSettings(patch: ScrapeSettingsPatch): Promise<SettingsView> {
  return patchScrapeSettings(patch)
}

export function saveConsumeSettings(
  channels: Record<string, ChannelSetting>,
): Promise<SettingsView> {
  return patchConsumeSettings({ channels })
}

export function saveWatchSettings(dirs: Record<string, string[]>): Promise<SettingsView> {
  return patchWatchSettings({ dirs })
}
