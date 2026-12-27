import client, { API_BASE_URL } from './client'
import type {
  Observation,
  ImageUploadResponse,
  EvidenceRecord,
  ValidationResult,
  Contradiction,
  MissingEvidenceItemDto,
} from '../types'

export const evidenceApi = {
  uploadImages: (taskId: number, files: File[], checklistItemKey: string) => {
    const form = new FormData()
    files.forEach(f => form.append('files', f))
    form.append('checklist_item_key', checklistItemKey)
    return client.post<ImageUploadResponse[]>(
      `/tasks/${taskId}/evidence/images`,
      form,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    ).then(r => r.data)
  },
  uploadDocument: (taskId: number, file: File, checklistItemKey: string) => {
    const form = new FormData()
    form.append('file', file)
    form.append('checklist_item_key', checklistItemKey)
    return client.post<EvidenceRecord>(
      `/tasks/${taskId}/evidence/documents`,
      form,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    ).then(r => r.data)
  },
  fileUrl: (taskId: number, evidenceId: number) =>
    `${API_BASE_URL}/tasks/${taskId}/evidence/${evidenceId}/file`,
  addObservation: (
    taskId: number,
    body: {
      checklist_item_key?: string
      original_transcript: string
      edited_text?: string
      language: string
      source: string
    }
  ) => client.post<Observation>(`/tasks/${taskId}/observations`, body).then(r => r.data),
  validate: (taskId: number) => client.post<ValidationResult[]>(`/tasks/${taskId}/validate`).then(r => r.data),
  missingEvidence: (taskId: number) =>
    client.get<MissingEvidenceItemDto[]>(`/tasks/${taskId}/missing-evidence`).then(r => r.data),
  contradictions: (taskId: number) => client.get<Contradiction[]>(`/tasks/${taskId}/contradictions`).then(r => r.data),
}
