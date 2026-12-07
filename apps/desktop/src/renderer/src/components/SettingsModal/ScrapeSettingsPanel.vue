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
        <div class="set-modal__provider-name">TMDB</div>
        <div class="sm-hint">{{ t('providerTmdbHint' /* i18n: 视频元数据与海报 */) }}</div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.bilibili" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">哔哩哔哩</div>
        <div class="sm-hint">{{ t('providerBilibiliHint' /* i18n: 视频元数据与分P */) }}</div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.bangumi" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">Bangumi</div>
        <div class="sm-hint">{{ t('providerBangumiHint' /* i18n: 番剧条目与简介 */) }}</div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.mikan" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">蜜柑</div>
        <div class="sm-hint">{{ t('providerMikanHint' /* i18n: 番剧资源搜索 */) }}</div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.googlebooks" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">Google Books</div>
        <div class="sm-hint">{{ t('providerGoogleBooksHint' /* i18n: 小说元数据与简介 */) }}</div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.openlibrary" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">Open Library</div>
        <div class="sm-hint">
          {{ t('providerOpenLibraryHint' /* i18n: 小说元数据（英文书更全） */) }}
        </div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.avcode" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">AV 番号</div>
        <div class="sm-hint">
          {{ t('providerAvCodeHint' /* i18n: 本地番号识别，不发起外部请求 */) }}
        </div>
      </div>
    </div>
    <div class="set-modal__provider">
      <n-switch v-model:value="providerFlags.javbus" :disabled="busy" />
      <div>
        <div class="set-modal__provider-name">JavBus</div>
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
  mikan: true,
  googlebooks: true,
  openlibrary: true,
  avcode: true,
  javbus: true,
})
const saving = ref(false)
const busy = computed(() => props.busy || saving.value)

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
      mikan: view?.scrape.providers?.mikan ?? true,
      googlebooks: view?.scrape.providers?.googlebooks ?? true,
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
