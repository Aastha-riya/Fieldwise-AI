import client from './client'
import type { AgentEvent } from '../types'

export const eventsApi = {
  poll: (taskId: number, sinceId?: number) => {
    const params = sinceId !== undefined ? { since_id: sinceId } : {}
    return client.get<AgentEvent[]>(`/tasks/${taskId}/events`, { params }).then(r => r.data)
  },
}
