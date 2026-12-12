<template>
  <section class="sm-panel set-modal__section">
    <div class="sm-panel__head">
      <h4 class="sm-panel__title">{{ t('scrapeChannels' /* i18n: 元数据渠道 */) }}</h4>
    </div>
    <p class="sm-hint">
      {{ t('scrapeChannelHint' /* i18n: 关闭的渠道不会发起请求，也不会再提示未配置。 */) }}
    </p>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.tmdb" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">
          TMDB
          <span
            v-if="providerState('tmdb')"
            class="set-modal__provider-state"
            :data-state="providerState('tmdb')"
          >
            {{ providerLabel('tmdb') }}
          </span>
        </div>
        <div class="sm-hint">{{ t('providerTmdbHint' /* i18n: 视频元数据与海报 */) }}</div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.bilibili" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">
          {{ t('bilibili' /* i18n: B 站 */) }}
          <span
            v-if="providerState('bilibili')"
            class="set-modal__provider-state"
            :data-state="providerState('bilibili')"
          >
            {{ providerLabel('bilibili') }}
          </span>
        </div>
        <div class="sm-hint">{{ t('providerBilibiliHint' /* i18n: 视频元数据与分P */) }}</div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.bangumi" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">
          Bangumi
          <span
            v-if="providerState('bangumi')"
            class="set-modal__provider-state"
            :data-state="providerState('bangumi')"
          >
            {{ providerLabel('bangumi') }}
          </span>
        </div>
        <div class="sm-hint">{{ t('providerBangumiHint' /* i18n: 番剧条目与简介 */) }}</div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.mangadex" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">
          MangaDex
          <span
            v-if="providerState('mangadex')"
            class="set-modal__provider-state"
            :data-state="providerState('mangadex')"
          >
            {{ providerLabel('mangadex') }}
          </span>
        </div>
        <div class="sm-hint">
          {{ t('providerMangaDexHint' /* i18n: 漫画标题、作者、标签与封面 */) }}
        </div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.infracomic" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">
          {{ t('infraComicSource' /* i18n: infra 漫画 */) }}
          <span
            v-if="providerState('infracomic')"
            class="set-modal__provider-state"
            :data-state="providerState('infracomic')"
          >
            {{ providerLabel('infracomic') }}
          </span>
        </div>
        <div class="sm-hint">
          {{ t('providerInfraComicHint' /* i18n: 禁漫、E-Hentai、nhentai 的本地元数据 */) }}
        </div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.mikan" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">
          {{ t('mikan' /* i18n: 蜜柑 */) }}
          <span
            v-if="providerState('mikan')"
            class="set-modal__provider-state"
            :data-state="providerState('mikan')"
          >
            {{ providerLabel('mikan') }}
          </span>
        </div>
        <div class="sm-hint">{{ t('providerMikanHint' /* i18n: 番剧资源搜索 */) }}</div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.googlebooks" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">
          Google Books
          <span
            v-if="providerState('googlebooks')"
            class="set-modal__provider-state"
            :data-state="providerState('googlebooks')"
          >
            {{ providerLabel('googlebooks') }}
          </span>
        </div>
        <div class="sm-hint">{{ t('providerGoogleBooksHint' /* i18n: 小说元数据与简介 */) }}</div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.infra" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">
          {{ t('providerInfraNovelName' /* i18n: 中文网文（infra） */) }}
          <span
            v-if="providerState('infra')"
            class="set-modal__provider-state"
            :data-state="providerState('infra')"
          >
            {{ providerLabel('infra') }}
          </span>
        </div>
        <div class="sm-hint">
          {{ t('providerInfraHint' /* i18n: 番茄、起点、刺猬猫的本地元数据 */) }}
        </div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.openlibrary" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">
          Open Library
          <span
            v-if="providerState('openlibrary')"
            class="set-modal__provider-state"
            :data-state="providerState('openlibrary')"
          >
            {{ providerLabel('openlibrary') }}
          </span>
        </div>
        <div class="sm-hint">
          {{ t('providerOpenLibraryHint' /* i18n: 小说元数据（英文书更全） */) }}
        </div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.avcode" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">
          {{ t('providerAvCodeName' /* i18n: AV 番号 */) }}
          <span
            v-if="providerState('avcode')"
            class="set-modal__provider-state"
            :data-state="providerState('avcode')"
          >
            {{ providerLabel('avcode') }}
          </span>
        </div>
        <div class="sm-hint">
          {{ t('providerAvCodeHint' /* i18n: 本地番号识别，不发起外部请求 */) }}
        </div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.javbus" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">
          JavBus
          <span
            v-if="providerState('javbus')"
            class="set-modal__provider-state"
            :data-state="providerState('javbus')"
          >
            {{ providerLabel('javbus') }}
          </span>
        </div>
        <div class="sm-hint">
          {{ t('providerJavbusHint' /* i18n: 取封面、演员、类别与发行信息 */) }}
        </div>
      </div>
    </div>
  </section>

  <section class="sm-panel set-modal__section">
    <div class="sm-panel__head">
      <h4 class="sm-panel__title">{{ t('providerCredentials' /* i18n: 凭据 */) }}</h4>
    </div>
    <p v-if="view?.scrape.tmdb.envLocked" class="sm-hint">
      {{ t('tmdbKeyIsProvidedByAn' /* i18n: TMDB Key 由环境变量提供 */) }}
    </p>
    <n-form-item label="TMDB API Key">
      <n-input
        v-model:value="tmdbKey"
        type="password"
        show-password-on="click"
        :disabled="busy || !providerFlags.tmdb || view?.scrape.tmdb.envLocked"
        :placeholder="tmdbPlaceholder"
      />
    </n-form-item>
    <p v-if="view?.scrape.bangumi.envLocked" class="sm-hint">
      {{ t('bangumiTokenIsProvidedByAn' /* i18n: Bangumi Token 由环境变量提供 */) }}
    </p>
    <n-form-item :label="t('bangumiTokenOptional' /* i18n: Bangumi Token（可选） */)">
      <n-input
        v-model:value="bangumiToken"
        type="password"
        show-password-on="click"
        :disabled="busy || !providerFlags.bangumi || view?.scrape.bangumi.envLocked"
        :placeholder="bangumiPlaceholder"
      />
    </n-form-item>
    <p v-if="view?.scrape.mikan.envLocked" class="sm-hint">
      {{ t('mikanAddressIsProvidedByAn' /* i18n: 蜜柑地址由环境变量提供 */) }}
    </p>
    <n-form-item :label="t('mikanBaseUrl' /* i18n: 蜜柑 Base URL */)">
      <n-input
        v-model:value="mikanUrl"
        :disabled="busy || !providerFlags.mikan || view?.scrape.mikan.envLocked"
      />
    </n-form-item>
    <n-button size="small" type="primary" :loading="busy" @click="save">
      {{ t('save' /* i18n: 保存 */) }}
    </n-button>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NFormItem, NInput, NSwitch } from 'naive-ui'
import { notify } from '@/application/notify'
import { saveScrapeSettings, type SettingsView } from '@/hooks/useSettingsSave'

const props = defineProps<{ view: SettingsView | null; busy: boolean }>()
const emit = defineEmits<{ 'update:view': [value: SettingsView] }>()
const { t } = useI18n()

const tmdbKey = ref('')
const bangumiToken = ref('')
const mikanUrl = ref('')
const providerFlags = ref({
  tmdb: true,
  bilibili: true,
  bangumi: true,
  mangadex: true,
  infracomic: true,
  mikan: true,
  googlebooks: true,
  infra: true,
  openlibrary: true,
  avcode: true,
  javbus: true,
})
const saving = ref(false)
const busy = computed(() => props.busy || saving.value)
const catalog = computed(
  () => new Map((props.view?.scrape.providerCatalog ?? []).map((item) => [item.id, item])),
)

function providerState(id: string): string {
  return catalog.value.get(id)?.status ?? ''
}

function providerLabel(id: string): string {
  const status = providerState(id)
  if (status === 'needs_config') return t('providerNeedsConfig' /* i18n: 待配置 */)
  if (status === 'disabled') return t('providerDisabled' /* i18n: 已停用 */)
  if (status === 'ready') return t('providerReady' /* i18n: 就绪 */)
  return ''
}

const tmdbPlaceholder = computed(() =>
  props.view?.scrape.tmdb.configured
    ? t('configuredName1' /* i18n: 已配置 {name1} */, {
        name1: props.view.scrape.tmdb.hint ?? '',
      }).trim()
    : t('notConfigured' /* i18n: 未配置 */),
)
const bangumiPlaceholder = computed(() =>
  props.view?.scrape.bangumi.configured
    ? t('configuredName1' /* i18n: 已配置 {name1} */, {
        name1: props.view.scrape.bangumi.hint ?? '',
      }).trim()
    : t('optional' /* i18n: 可选 */),
)

watch(
  () => props.view,
  (view) => {
    tmdbKey.value = ''
    bangumiToken.value = ''
    mikanUrl.value = view?.scrape.mikan.baseUrl ?? ''
    providerFlags.value = {
      tmdb: view?.scrape.providers?.tmdb ?? true,
      bilibili: view?.scrape.providers?.bilibili ?? true,
      bangumi: view?.scrape.providers?.bangumi ?? true,
      mangadex: view?.scrape.providers?.mangadex ?? true,
      infracomic: view?.scrape.providers?.infracomic ?? true,
      mikan: view?.scrape.providers?.mikan ?? true,
      googlebooks: view?.scrape.providers?.googlebooks ?? true,
      infra: view?.scrape.providers?.infra ?? true,
      openlibrary: view?.scrape.providers?.openlibrary ?? true,
      avcode: view?.scrape.providers?.avcode ?? true,
      javbus: view?.scrape.providers?.javbus ?? true,
    }
  },
  { immediate: true },
)

async function save(): Promise<void> {
  saving.value = true
  try {
    const body: {
      tmdbApiKey?: string
      bangumiAccessToken?: string
      mikanBaseUrl?: string
      providers?: Record<string, boolean>
    } = { providers: { ...providerFlags.value } }
    if (!props.view?.scrape.tmdb.envLocked && tmdbKey.value.trim()) {
      body.tmdbApiKey = tmdbKey.value.trim()
    }
    if (!props.view?.scrape.bangumi.envLocked && bangumiToken.value.trim()) {
      body.bangumiAccessToken = bangumiToken.value.trim()
    }
    if (!props.view?.scrape.mikan.envLocked) {
      body.mikanBaseUrl = mikanUrl.value.trim()
    }
    emit('update:view', await saveScrapeSettings(body))
    notify.toast.success(t('saved' /* i18n: 已保存 */))
  } catch (error) {
    notify.fromError(error, {
      context: t('saveScrapingSettings' /* i18n: 保存刮削设置 */),
    })
  } finally {
    saving.value = false
  }
}
</script>
