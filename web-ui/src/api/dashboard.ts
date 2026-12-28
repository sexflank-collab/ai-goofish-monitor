import { http } from '@/lib/http'
import type { DashboardSnapshot } from '@/types/dashboard.d.ts'

export async function getDashboardSummary(activityLimit?: number): Promise<DashboardSnapshot> {
  const query = activityLimit ? `?activity_limit=${Math.max(1, Math.min(50, Math.floor(activityLimit)))}` : ''
  return await http(`/api/dashboard/summary${query}`)
}
