<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { BellRing, RefreshCw, Sparkles, ArrowUpRight } from 'lucide-vue-next'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { getDashboardSummary } from '@/api/dashboard'
import type { DashboardActivity } from '@/types/dashboard.d.ts'

const router = useRouter()
const { t, locale } = useI18n()
const activities = ref<DashboardActivity[]>([])
const isLoading = ref(false)
const error = ref<string | null>(null)

const recommendations = computed(() =>
  activities.value.filter((activity) => activity.type === 'recommendation'),
)

function formatTime(value: string | null): string {
  if (!value) return t('reminders.unknownTime')
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat(locale.value === 'zh-CN' ? 'zh-CN' : 'en-US', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

async function refresh() {
  isLoading.value = true
  error.value = null
  try {
    const snapshot = await getDashboardSummary(50)
    activities.value = snapshot.recent_activities
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : t('reminders.loadFailed')
  } finally {
    isLoading.value = false
  }
}

function openResult(activity: DashboardActivity) {
  if (!activity.filename) return
  router.push({ name: 'Results', query: { file: activity.filename } })
}

onMounted(refresh)
</script>

<template>
  <div class="mx-auto max-w-4xl space-y-5">
    <div class="flex items-start justify-between gap-3">
      <div>
        <div class="flex items-center gap-2">
          <BellRing class="h-6 w-6 text-primary" />
          <h1 class="text-2xl font-bold text-slate-800">{{ t('reminders.title') }}</h1>
        </div>
        <p class="mt-2 text-sm leading-6 text-slate-500">{{ t('reminders.description') }}</p>
      </div>
      <Button variant="outline" size="sm" :disabled="isLoading" @click="refresh">
        <RefreshCw class="h-4 w-4" :class="{ 'animate-spin': isLoading }" />
        <span class="hidden sm:inline">{{ t('common.refresh') }}</span>
      </Button>
    </div>

    <div v-if="error" class="app-alert-error" role="alert">{{ error }}</div>

    <Card v-if="isLoading && activities.length === 0" class="app-surface border-none">
      <CardContent class="py-12 text-center text-sm text-slate-500">{{ t('common.loading') }}</CardContent>
    </Card>

    <Card v-else-if="recommendations.length === 0" class="app-surface border-none">
      <CardContent class="flex flex-col items-center py-14 text-center">
        <div class="mb-4 rounded-2xl bg-primary/10 p-4 text-primary">
          <Sparkles class="h-8 w-8" />
        </div>
        <h2 class="font-semibold text-slate-800">{{ t('reminders.emptyTitle') }}</h2>
        <p class="mt-2 max-w-md text-sm leading-6 text-slate-500">{{ t('reminders.emptyDescription') }}</p>
        <Button class="mt-5" @click="router.push({ name: 'Tasks' })">{{ t('reminders.goTasks') }}</Button>
      </CardContent>
    </Card>

    <div v-else class="space-y-3">
      <div class="flex items-center justify-between text-xs text-slate-500">
        <span>{{ t('reminders.recentCount', { count: recommendations.length }) }}</span>
        <span>{{ t('reminders.latestFirst') }}</span>
      </div>
      <Card v-for="activity in recommendations" :key="activity.id" class="app-surface border-none">
        <CardContent class="flex items-start gap-3 p-4 sm:p-5">
          <div class="mt-0.5 rounded-xl bg-amber-500/10 p-2.5 text-amber-600">
            <Sparkles class="h-5 w-5" />
          </div>
          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-2">
              <span class="rounded-full bg-primary/10 px-2.5 py-1 text-xs font-semibold text-primary">{{ activity.status }}</span>
              <span class="text-xs text-slate-400">{{ formatTime(activity.timestamp) }}</span>
            </div>
            <h2 class="mt-2 break-words font-semibold leading-6 text-slate-800">{{ activity.title }}</h2>
            <p class="mt-1 text-sm text-slate-500">{{ activity.task_name }} · {{ activity.keyword }}</p>
            <p v-if="activity.detail" class="mt-2 text-sm font-medium text-slate-700">{{ activity.detail }}</p>
          </div>
          <Button
            v-if="activity.filename"
            variant="ghost"
            size="icon"
            class="shrink-0"
            :aria-label="t('reminders.openResult')"
            @click="openResult(activity)"
          >
            <ArrowUpRight class="h-5 w-5" />
          </Button>
        </CardContent>
      </Card>
    </div>

    <p class="text-xs leading-5 text-slate-400">{{ t('reminders.historyNote') }}</p>
  </div>
</template>
