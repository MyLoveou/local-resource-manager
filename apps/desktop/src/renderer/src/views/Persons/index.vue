<template>
  <div class="persons">
    <div class="persons__head">
      <h2>{{ t('3d32d1a3e6899e5a') }}</h2>
      <n-button size="small" type="primary" @click="editorOpen = true">
        {{ t('2f7b0adfad858651') }}
      </n-button>
    </div>
    <p class="persons__hint">
      {{ t('472c7fb8500e8daa') }}
    </p>
    <div class="persons__toolbar">
      <n-input
        v-model:value="q"
        size="small"
        clearable
        :placeholder="t('5f8b47f0823dca80')"
        @update:value="load"
      />
    </div>
    <div v-if="loading" class="persons__empty">
      {{ t('069aa5c9b5a69ca9') }}
    </div>
    <div v-else-if="persons.length === 0" class="persons__empty">
      {{ t('b6982aa7b6d790a5') }}
    </div>
    <div v-else class="persons__grid">
      <button
        v-for="person in persons"
        :key="person.id"
        type="button"
        class="persons__card"
        @click="router.push(`/persons/${person.id}`)"
      >
        <span class="persons__cover">
          <img
            v-if="person.coverPath"
            :src="resolveLibraryMediaUrl(person.coverPath)"
            alt=""
            loading="lazy"
          />
          <span v-else class="persons__placeholder">{{ person.name.slice(0, 1) }}</span>
        </span>
        <span class="persons__body">
          <strong>{{ person.name }}</strong>
          <span>{{ person.resourceCount }} {{ t('413ddbd77b3677a9') }}</span>
        </span>
      </button>
    </div>
    <PersonEditorModal v-model:show="editorOpen" @saved="load" />
  </div>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NInput } from 'naive-ui'
import PersonEditorModal from '@/components/PersonEditorModal/index.vue'
import { notify } from '@/application/notify'
import { listPersons, resolveLibraryMediaUrl } from '@/infrastructure/http'
import type { Person } from '@/domain'
const router = useRouter()
const persons = ref<Person[]>([])
const q = ref('')
const loading = ref(false)
const editorOpen = ref(false)
async function load(): Promise<void> {
  loading.value = true
  try {
    persons.value = await listPersons(q.value.trim() || undefined)
  } catch (error) {
    notify.fromError(error, {
      context: t('f63f63c91eb110d7'),
    })
  } finally {
    loading.value = false
  }
}
onMounted(() => void load())
</script>

<style scoped lang="less">
.persons {
  height: 100%;
  overflow: auto;
  padding: 20px;
}

.persons__head {
  display: flex;
  align-items: center;
  justify-content: space-between;

  h2 {
    margin: 0;
    font-size: 18px;
  }
}

.persons__hint {
  margin: 8px 0 12px;
  color: var(--sm-color-text-muted);
  font-size: 12px;
}

.persons__toolbar {
  width: min(320px, 100%);
  margin-bottom: 14px;
}

.persons__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
  gap: 12px;
}

.persons__card {
  display: flex;
  gap: 10px;
  padding: 8px;
  border: 1px solid var(--sm-color-border);
  border-radius: 12px;
  background: var(--sm-color-bg-surface);
  color: var(--sm-color-text);
  cursor: pointer;
  text-align: left;

  &:hover {
    border-color: var(--sm-color-primary);
  }
}

.persons__cover {
  flex: 0 0 72px;
  width: 72px;
  height: 72px;
  overflow: hidden;
  border-radius: 8px;
  background: var(--sm-color-bg-muted, #f1f1f1);

  img {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
}

.persons__placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  color: var(--sm-color-text-muted);
  font-size: 24px;
}

.persons__body {
  display: flex;
  min-width: 0;
  flex-direction: column;
  justify-content: center;
  gap: 3px;

  strong,
  span {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  strong {
    font-size: 14px;
  }
  span {
    color: var(--sm-color-text-muted);
    font-size: 11px;
  }
}

.persons__empty {
  padding: 20px;
  color: var(--sm-color-text-muted);
  font-size: 13px;
}
</style>
