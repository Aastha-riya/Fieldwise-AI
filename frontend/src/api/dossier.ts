import client, { API_BASE_URL } from './client'
import type { DossierResponse, DemoSeedResponse } from '../types'

export const dossierApi = {
  generate: (taskId: number) => client.post<DossierResponse>(`/tasks/${taskId}/dossier`).then(r => r.data),
  downloadUrl: (taskId: number) => `${API_BASE_URL}/tasks/${taskId}/dossier/download`,
}

export const demoApi = {
  seed: (scenario: string) => client.post<DemoSeedResponse>(`/demo/seed/${scenario}`).then(r => r.data),
}
