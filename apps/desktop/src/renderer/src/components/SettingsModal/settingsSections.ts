/**
 * 设置弹窗的 section 元数据：文案、搜索关键字、分组与按需加载的面板组件。
 *
 * 壳只消费这里产出的 sections/groups，新增设置项只需要加一条元数据和一个面板。
 */
import { computed, defineAsyncComponent, type Component, type ComputedRef } from 'vue'
import { t } from '@/i18n'
import type { SettingsNavGroup, SettingsTab } from './settingsNavigation'

export interface SettingsSection {
  id: SettingsTab
  label: string
  desc: string
  keywords: string
  /** 壳是否把设置快照 `view` 传给这个面板。 */
  needsView: boolean
  /** 面板是否声明了 `busy` prop（禁用态由面板自己的保存流程驱动）。 */
  needsBusy: boolean
  component: Component
}

export type SettingsGroup = SettingsNavGroup<SettingsSection>

// 面板在首次切到对应 tab 时才加载并挂载，别处不再静态 import 这些面板。
const ScrapeSettingsPanel = defineAsyncComponent(() => import('./ScrapeSettingsPanel.vue'))
const WatchSettingsPanel = defineAsyncComponent(() => import('./WatchSettingsPanel.vue'))
const ParseSettingsPanel = defineAsyncComponent(() => import('./ParseSettingsPanel.vue'))
const ConsumeSettingsPanel = defineAsyncComponent(() => import('./ConsumeSettingsPanel.vue'))
const AssistantSettingsPanel = defineAsyncComponent(() => import('./AssistantSettingsPanel.vue'))
const InterfaceSettingsPanel = defineAsyncComponent(() => import('./InterfaceSettingsPanel.vue'))
const SystemPathsPanel = defineAsyncComponent(() => import('./SystemPathsPanel.vue'))
const NetworkSettingsPanel = defineAsyncComponent(() => import('./NetworkSettingsPanel.vue'))
const UpdateSettingsPanel = defineAsyncComponent(() => import('./UpdateSettingsPanel.vue'))

export function useSettingsSections(): {
  sections: ComputedRef<SettingsSection[]>
  groups: ComputedRef<SettingsGroup[]>
} {
  const sections = computed<SettingsSection[]>(() => [
    {
      id: 'scrape',
      label: t('scrape' /* i18n: 刮削 */),
      desc: t('settingsScrapeDesc' /* i18n: 刮削源、自动匹配与字段映射 */),
      keywords: 'scrape metadata source match provider 刮削 元数据 匹配 来源',
      needsView: true,
      needsBusy: true,
      component: ScrapeSettingsPanel,
    },
    {
      id: 'watch',
      label: t('watchedFolders' /* i18n: 监视目录 */),
      desc: t('settingsWatchDesc' /* i18n: 监视目录与自动入库规则 */),
      keywords: 'watch folder auto import 监视 目录 自动 入库',
      needsView: true,
      needsBusy: true,
      component: WatchSettingsPanel,
    },
    {
      id: 'parse',
      label: t('nameParsing' /* i18n: 命名解析 */),
      desc: t('settingsParseDesc' /* i18n: 文件名解析正则与归类 */),
      keywords: 'parse regex filename pattern 解析 正则 文件名 命名',
      needsView: true,
      needsBusy: false,
      component: ParseSettingsPanel,
    },
    {
      id: 'consume',
      label: t('playbackChannel' /* i18n: 消费渠道 */),
      desc: t('settingsConsumeDesc' /* i18n: 各类型资源的默认打开方式 */),
      keywords: 'open player external command 播放 打开 渠道 默认',
      needsView: true,
      needsBusy: true,
      component: ConsumeSettingsPanel,
    },
    {
      id: 'assistant',
      label: t('aiAssistant' /* i18n: AI 助手 */),
      desc: t('settingsAssistantDesc' /* i18n: AI 助手连接与模型 */),
      keywords: 'ai assistant model ollama openai api 助手 模型 地址',
      needsView: false,
      needsBusy: false,
      component: AssistantSettingsPanel,
    },
    {
      id: 'interface',
      label: t('interface' /* i18n: 界面 */),
      desc: t('settingsInterfaceDesc' /* i18n: 资源类型与隐私入口可见性 */),
      keywords: 'interface visibility privacy vault 界面 可见 隐私',
      needsView: false,
      needsBusy: false,
      component: InterfaceSettingsPanel,
    },
    {
      id: 'system',
      label: t('system' /* i18n: 系统 */),
      desc: t('settingsSystemDesc' /* i18n: 数据目录、备份与恢复 */),
      keywords: 'system path backup restore data directory 系统 路径 备份 恢复 数据库',
      needsView: true,
      needsBusy: false,
      component: SystemPathsPanel,
    },
    {
      id: 'network',
      label: t('network' /* i18n: 网络 */),
      desc: t('settingsNetworkDesc' /* i18n: 代理与刮削网络 */),
      keywords: 'network proxy http socks 网络 代理 直连 例外',
      needsView: true,
      needsBusy: true,
      component: NetworkSettingsPanel,
    },
    {
      id: 'update',
      label: t('update' /* i18n: 更新 */),
      desc: t('settingsUpdateDesc' /* i18n: 版本检查与安装 */),
      keywords: 'update version release 更新 版本 升级',
      needsView: false,
      needsBusy: false,
      component: UpdateSettingsPanel,
    },
  ])

  const groups = computed<SettingsGroup[]>(() => [
    {
      id: 'library',
      label: t('settingsGroupLibrary' /* i18n: 资源与整理 */),
      items: sections.value.filter((item) => ['scrape', 'watch', 'parse'].includes(item.id)),
    },
    {
      id: 'playback',
      label: t('settingsGroupPlayback' /* i18n: 播放与阅读 */),
      items: sections.value.filter((item) => item.id === 'consume'),
    },
    {
      id: 'assistant',
      label: t('settingsGroupAssistant' /* i18n: 智能助手 */),
      items: sections.value.filter((item) => item.id === 'assistant'),
    },
    {
      id: 'app',
      label: t('settingsGroupApp' /* i18n: 应用与系统 */),
      items: sections.value.filter((item) =>
        ['interface', 'system', 'network', 'update'].includes(item.id),
      ),
    },
  ])

  return { sections, groups }
}
