<template>
  <n-button size="small" @click="open">{{ t('gameRecent' /* i18n: 最近启动 */) }}</n-button>
  <n-drawer v-model:show="show" :width="420">
    <n-drawer-content closable :title="t('gameRecent' /* i18n: 最近启动 */)">
      <n-spin :show="busy">
        <n-list v-if="rows.length">
          <n-list-item v-for="row in rows" :key="row.id">
            <strong>{{ row.title }}</strong>
            <p>
              {{ row.lastLaunch }} · {{ t('gameLaunchCount' /* i18n: 启动次数 */) }}
              {{ row.launchCount }}
            </p>
            <template #suffix>
              <n-button
                :disabled="busy"
                @click="
                  run(async () => {
                    if (await launchGame(row.id)) rows = await recentGames()
                  })
                "
              >
                {{ t('gameLaunch' /* i18n: 启动游戏 */) }}
              </n-button>
            </template>
          </n-list-item>
        </n-list>
        <n-empty
          v-else-if="!busy"
          :description="t('gameHistoryEmpty' /* i18n: 从资源库启动游戏后，记录会显示在这里 */)"
        />
      </n-spin>
    </n-drawer-content>
  </n-drawer>
</template>
<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  NButton,
  NDrawer,
  NDrawerContent,
  NEmpty,
  NList,
  NListItem,
  NSpin,
  useMessage,
} from 'naive-ui'
import { recentGames, launchGame, type GameLaunch } from '@/hooks/useGameHistory'
const show = ref(false),
  busy = ref(false),
  rows = ref<GameLaunch[]>([])
const { t } = useI18n(),
  message = useMessage()
async function run(fn: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  try {
    await fn()
  } catch (e) {
    message.error(e instanceof Error ? e.message : t('operationFailed' /* i18n: 操作失败 */))
  } finally {
    busy.value = false
  }
}
function open() {
  show.value = true
  void run(async () => {
    rows.value = await recentGames()
  })
}
</script>
