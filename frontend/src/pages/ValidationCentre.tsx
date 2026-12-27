import { useEffect, useState } from 'react'
import { ShieldCheck, AlertTriangle, Layers } from 'lucide-react'
import Layout from '../components/layout/Layout'
import LoadingSpinner from '../components/common/LoadingSpinner'
import ErrorMessage from '../components/common/ErrorMessage'
import MissingEvidenceItem from '../components/validation/MissingEvidenceItem'
import ContradictionCard from '../components/validation/ContradictionCard'
import { evidenceApi } from '../api/evidence'
import { tasksApi } from '../api/tasks'
import { extractApiError } from '../api/client'
import { useTaskStore } from '../store/taskStore'
import { ChecklistItemStatus, ValidationStatus } from '../types'
import type { ChecklistItem, ValidationResult, Contradiction } from '../types'

function statusClass(status: ValidationStatus | string): string {
  if (status === ValidationStatus.PASS) return 'bg-green-500/15 text-green-300'
  if (status === ValidationStatus.FAIL) return 'bg-red-500/15 text-red-300'
  return 'bg-amber-500/15 text-amber-300'
}

export default function ValidationCentre() {
  const { currentTask, setCurrentTask, checklist, setValidationResults, setContradictions } = useTaskStore()

  const [missingItems, setMissingItems] = useState<ChecklistItem[]>([])
  const [loadingMissing, setLoadingMissing] = useState(false)
  const [missingError, setMissingError] = useState<string | null>(null)

  const [contradictions, setLocalContradictions] = useState<Contradiction[]>([])
  const [loadingContra, setLoadingContra] = useState(false)
  const [contraError, setContraError] = useState<string | null>(null)

  const [validationRows, setValidationRows] = useState<ValidationResult[]>([])
  const [loadingValidation, setLoadingValidation] = useState(false)
  const [validationError, setValidationError] = useState<string | null>(null)

  async function loadAll(targetTaskId: number) {
    setLoadingMissing(true)
    setLoadingContra(true)
    setMissingError(null)
    setContraError(null)

    evidenceApi
      .missingEvidence(targetTaskId)
      .then((items) => {
        const mapped: ChecklistItem[] = items.map((item, idx) => {
          const existing = checklist.find((c) => c.item_key === item.item_key)
          return (
            existing ?? {
              id: idx,
              task_id: targetTaskId,
              item_key: item.item_key,
              label: item.label,
              description: undefined,
              mandatory: item.mandatory,
              evidence_type: item.evidence_type,
              status: ChecklistItemStatus.NEEDS_EVIDENCE,
              order_index: idx,
            }
          )
        })
        setMissingItems(mapped)
      })
      .catch((err: unknown) => {
        setMissingError(extractApiError(err, 'Failed to load missing evidence'))
      })
      .finally(() => setLoadingMissing(false))

    evidenceApi
      .contradictions(targetTaskId)
      .then((items) => {
        setLocalContradictions(items)
        setContradictions(items)
      })
      .catch((err: unknown) => {
        setContraError(extractApiError(err, 'Failed to load contradictions'))
      })
      .finally(() => setLoadingContra(false))
  }

  useEffect(() => {
    if (currentTask) {
      loadAll(currentTask.id)
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentTask?.id])

  async function runValidation() {
    if (!currentTask) return
    setLoadingValidation(true)
    setValidationError(null)
    try {
      const results = await evidenceApi.validate(currentTask.id)
      setValidationRows(results)
      setValidationResults(results)
      // Refresh task status & validation lists after running rules
      const updatedTask = await tasksApi.get(currentTask.id)
      setCurrentTask(updatedTask)
      await loadAll(currentTask.id)
    } catch (err: unknown) {
      setValidationError(extractApiError(err, 'Failed to run validation'))
    } finally {
      setLoadingValidation(false)
    }
  }

  if (!currentTask) {
    return (
      <Layout pageTitle="Validation Centre">
        <div className="flex flex-col items-center justify-center gap-3 py-24 text-slate-500">
          <ShieldCheck size={36} />
          <p className="text-base font-medium">No task selected</p>
          <p className="text-sm">Select a task from the Dashboard to run validation.</p>
        </div>
      </Layout>
    )
  }

  return (
    <Layout pageTitle="Validation Centre">
      <div className="space-y-8">
        {/* Task header */}
        <div className="rounded-xl border border-slate-border bg-navy-800 px-5 py-4">
          <p className="text-xs font-semibold uppercase tracking-widest text-slate-400">
            Current Task
          </p>
          <p className="mt-1 text-sm font-medium text-white">{currentTask.title}</p>
        </div>

        {/* Missing evidence */}
        <section>
          <div className="mb-3 flex items-center gap-2">
            <AlertTriangle size={16} className="text-amber-400" />
            <h2 className="text-sm font-semibold text-white">Missing Evidence</h2>
            {!loadingMissing && (
              <span className="rounded-full bg-slate-700 px-2 py-0.5 text-xs text-slate-400">
                {missingItems.length}
              </span>
            )}
          </div>
          {loadingMissing && <LoadingSpinner label="Loading missing evidence…" />}
          {missingError && <ErrorMessage message={missingError} />}
          {!loadingMissing && !missingError && (
            missingItems.length === 0 ? (
              <p className="text-sm text-slate-500">No missing evidence — all items have submissions.</p>
            ) : (
              <div className="space-y-2">
                {missingItems.map((item) => (
                  <MissingEvidenceItem key={item.id} item={item} />
                ))}
              </div>
            )
          )}
        </section>

        {/* Contradictions */}
        <section>
          <div className="mb-3 flex items-center gap-2">
            <Layers size={16} className="text-orange-400" />
            <h2 className="text-sm font-semibold text-white">Contradictions</h2>
            {!loadingContra && (
              <span className="rounded-full bg-slate-700 px-2 py-0.5 text-xs text-slate-400">
                {contradictions.length}
              </span>
            )}
          </div>
          {loadingContra && <LoadingSpinner label="Loading contradictions…" />}
          {contraError && <ErrorMessage message={contraError} />}
          {!loadingContra && !contraError && (
            contradictions.length === 0 ? (
              <p className="text-sm text-slate-500">No contradictions detected.</p>
            ) : (
              <div className="space-y-3">
                {contradictions.map((c) => (
                  <ContradictionCard key={c.id} contradiction={c} />
                ))}
              </div>
            )
          )}
        </section>

        {/* Validation results */}
        <section>
          <div className="mb-3 flex items-center justify-between gap-4">
            <div className="flex items-center gap-2">
              <ShieldCheck size={16} className="text-accent-teal" />
              <h2 className="text-sm font-semibold text-white">Validation Results</h2>
            </div>
            <button
              onClick={runValidation}
              disabled={loadingValidation}
              className="flex items-center gap-1.5 rounded-lg bg-accent-teal px-4 py-2 text-sm font-medium text-navy-900 hover:bg-teal-500 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              {loadingValidation ? 'Running…' : 'Run Validation'}
            </button>
          </div>

          {loadingValidation && <LoadingSpinner label="Running validation…" />}
          {validationError && <ErrorMessage message={validationError} />}

          {!loadingValidation && validationRows.length > 0 && (
            <div className="overflow-x-auto rounded-xl border border-slate-border">
              <table className="min-w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-border bg-navy-900">
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-widest text-slate-400">
                      Checklist Item
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-widest text-slate-400">
                      Status
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-widest text-slate-400">
                      Rule
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-widest text-slate-400">
                      Reason
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-widest text-slate-400">
                      Determined By
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-border bg-navy-800">
                  {validationRows.map((row, idx) => {
                    const item = checklist.find((c) => c.item_key === row.checklist_item_key)
                    return (
                      <tr key={`${row.checklist_item_key}-${row.rule_id ?? idx}`} className="hover:bg-navy-900/50">
                        <td className="px-4 py-3 text-white">
                          {item?.label ?? row.checklist_item_key}
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${statusClass(row.status)}`}
                          >
                            {row.status}
                          </span>
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-slate-400">
                          {row.rule_id ?? '—'}
                        </td>
                        <td className="px-4 py-3 text-slate-300 max-w-xs">
                          {row.reason ?? '—'}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-400">{row.determined_by}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}

          {!loadingValidation && validationRows.length === 0 && !validationError && (
            <p className="text-sm text-slate-500">
              Click "Run Validation" to validate evidence against checklist rules.
            </p>
          )}
        </section>
      </div>
    </Layout>
  )
}
