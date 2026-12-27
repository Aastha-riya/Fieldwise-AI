import { create } from 'zustand'
import type { Task, ChecklistItem, EvidenceRecord, AgentEvent, ValidationResult, Contradiction } from '../types'

interface TaskSlice {
  tasks: Task[]
  currentTask: Task | null
  checklist: ChecklistItem[]
  evidence: EvidenceRecord[]
  events: AgentEvent[]
  validationResults: ValidationResult[]
  contradictions: Contradiction[]
  lastEventId: number

  setTasks: (tasks: Task[]) => void
  setCurrentTask: (task: Task | null) => void
  setChecklist: (items: ChecklistItem[]) => void
  setEvidence: (records: EvidenceRecord[]) => void
  appendEvents: (newEvents: AgentEvent[]) => void
  setValidationResults: (results: ValidationResult[]) => void
  setContradictions: (items: Contradiction[]) => void
  reset: () => void
}

interface UISlice {
  isLoading: boolean
  error: string | null
  setLoading: (v: boolean) => void
  setError: (msg: string | null) => void
}

const initialTaskState = {
  tasks: [],
  currentTask: null,
  checklist: [],
  evidence: [],
  events: [],
  validationResults: [],
  contradictions: [],
  lastEventId: 0,
}

export const useTaskStore = create<TaskSlice & UISlice>((set) => ({
  ...initialTaskState,
  isLoading: false,
  error: null,

  setTasks: (tasks) => set({ tasks }),
  setCurrentTask: (currentTask) => set({ currentTask }),
  setChecklist: (checklist) => set({ checklist }),
  setEvidence: (evidence) => set({ evidence }),
  appendEvents: (newEvents) =>
    set((state) => {
      if (newEvents.length === 0) return state
      const byId = new Map(state.events.map((e) => [e.id, e]))
      for (const evt of newEvents) {
        byId.set(evt.id, evt)
      }
      const merged = Array.from(byId.values()).sort((a, b) => a.id - b.id)
      const lastEventId = merged.length > 0 ? merged[merged.length - 1].id : 0
      return { events: merged, lastEventId }
    }),
  setValidationResults: (validationResults) => set({ validationResults }),
  setContradictions: (contradictions) => set({ contradictions }),
  reset: () => set(initialTaskState),

  setLoading: (isLoading) => set({ isLoading }),
  setError: (error) => set({ error }),
}))
