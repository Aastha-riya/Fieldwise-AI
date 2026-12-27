import client from './client'
import type { Task, TaskDetail, ChecklistItem, CreateTaskRequest, NextActionResponse, TaskStatus } from '../types'

export const tasksApi = {
  list: () => client.get<Task[]>('/tasks').then(r => r.data),
  get: (id: number) => client.get<TaskDetail>(`/tasks/${id}`).then(r => r.data),
  create: (body: CreateTaskRequest) => client.post<Task>('/tasks', body).then(r => r.data),
  start: (id: number) => client.post<{ task_id: number; status: TaskStatus }>(`/tasks/${id}/start`).then(r => r.data),
  checklist: (id: number) => client.get<ChecklistItem[]>(`/tasks/${id}/checklist`).then(r => r.data),
  nextAction: (id: number, message?: string) =>
    client.post<NextActionResponse>(`/tasks/${id}/next-action`, message ? { message } : undefined).then(r => r.data),
  escalate: (id: number, reason: string, category: string) =>
    client.post(`/tasks/${id}/escalate`, { reason, category }).then(r => r.data),
}
