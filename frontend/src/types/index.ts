// ─── Enums ────────────────────────────────────────────────────────────────

export enum TaskStatus {
  CREATED = 'CREATED',
  IN_PROGRESS = 'IN_PROGRESS',
  NEEDS_EVIDENCE = 'NEEDS_EVIDENCE',
  NEEDS_CLARIFICATION = 'NEEDS_CLARIFICATION',
  READY_FOR_REVIEW = 'READY_FOR_REVIEW',
  COMPLETED = 'COMPLETED',
  ESCALATED = 'ESCALATED',
}

export enum ChecklistItemStatus {
  PENDING = 'PENDING',
  IN_PROGRESS = 'IN_PROGRESS',
  NEEDS_EVIDENCE = 'NEEDS_EVIDENCE',
  PASS = 'PASS',
  FAIL = 'FAIL',
  UNVERIFIED = 'UNVERIFIED',
}

export enum EvidenceSourceType {
  IMAGE = 'IMAGE',
  DOCUMENT = 'DOCUMENT',
  VOICE = 'VOICE',
  MANUAL = 'MANUAL',
}

export enum EvidenceVerificationStatus {
  VERIFIED = 'VERIFIED',
  UNVERIFIED = 'UNVERIFIED',
  MISSING = 'MISSING',
  CONFLICTING = 'CONFLICTING',
}

export enum ValidationStatus {
  PASS = 'PASS',
  FAIL = 'FAIL',
  UNVERIFIED = 'UNVERIFIED',
}

export enum ObservationSource {
  VOICE = 'VOICE',
  MANUAL = 'MANUAL',
}

// ─── Core models ──────────────────────────────────────────────────────────

export interface Task {
  id: number
  title: string
  description?: string
  status: TaskStatus
  worker_id: string
  task_pack_id: string
  created_at: string   // ISO 8601 UTC
  updated_at?: string
  checklist_progress?: number
}

export interface ChecklistItem {
  id: number
  task_id: number
  item_key: string
  label: string
  description?: string
  mandatory: boolean
  evidence_type: EvidenceSourceType
  status: ChecklistItemStatus
  order_index: number
}

export interface EvidenceRecord {
  id: number
  task_id: number
  checklist_item_id: number
  source_type: EvidenceSourceType
  original_ref: string
  extracted_value?: string
  confidence: number        // 0.0 – 1.0
  verification_status: EvidenceVerificationStatus
  file_path?: string
  quality_status?: string   // 'ACCEPTABLE' | 'BLURRED'
  created_at: string
}

export interface Observation {
  id: number
  task_id: number
  checklist_item_id?: number
  original_transcript: string
  edited_text?: string
  language: string          // BCP-47
  source: ObservationSource
  created_at: string
}

export interface ValidationResult {
  id?: number
  task_id?: number
  checklist_item_id?: number
  checklist_item_key: string
  status: ValidationStatus
  rule_id?: string
  reason?: string
  determined_by: 'DETERMINISTIC' | 'LLM_OVERRIDE_REJECTED'
  created_at?: string
}

export interface MissingEvidenceItemDto {
  item_key: string
  label: string
  evidence_type: EvidenceSourceType
  mandatory: boolean
}

export interface Contradiction {
  id: number
  task_id: number
  evidence_record_id_1: number
  evidence_record_id_2: number
  field_name: string
  value_1: string
  value_2: string
  source_type_1: EvidenceSourceType
  source_type_2: EvidenceSourceType
  resolved: boolean
  created_at: string
}

export interface AgentEvent {
  id: number
  task_id: number
  event_type: string
  tool_name?: string
  description: string
  input_params_json?: string
  output_summary?: string
  created_at: string
}

export interface Escalation {
  id: number
  task_id: number
  reason: string
  category: string
  task_state_snapshot_json: string
  created_at: string
}

export interface TaskDossier {
  id: number
  task_id: number
  file_path: string
  download_url: string
  generated_at: string
}

// ─── API request / response shapes ───────────────────────────────────────

export interface CreateTaskRequest {
  task_pack_id: string
  worker_id: string
  title: string
}

export interface TaskDetail extends Task {
  checklist_items: ChecklistItem[]
  evidence_records: EvidenceRecord[]
  agent_events: AgentEvent[]
}

export interface ImageUploadResponse {
  evidence_record_id: number
  quality_status: string
  laplacian_variance: number
  confidence: number
  checklist_item_key: string
  action?: string | null
  verification_status?: EvidenceVerificationStatus
}

export interface DocumentUploadResponse {
  evidence_record_id: number
  extracted_fields: Record<string, { value: string; confidence: string; source_ref: string }>
  missing_fields: string[]
}

export interface NextActionItem {
  priority: number
  action_type: string
  description: string
  item_key: string
}

export interface NextActionResponse {
  status: TaskStatus
  next_actions: NextActionItem[]
  agent_events: number[]
  message: string
}

export interface DossierResponse {
  dossier_id: number
  task_id?: number
  download_url: string
  generated_at: string
}

export interface DemoSeedResponse {
  task_id: number
  scenario: string
  message: string
}
