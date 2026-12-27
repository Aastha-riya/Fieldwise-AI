import { useState } from 'react'
import { FileText, Download, AlertTriangle } from 'lucide-react'
import Layout from '../components/layout/Layout'
import LoadingSpinner from '../components/common/LoadingSpinner'
import ErrorMessage from '../components/common/ErrorMessage'
import StatusBadge from '../components/common/StatusBadge'
import { dossierApi } from '../api/dossier'
import { extractApiError } from '../api/client'
import { useTaskStore } from '../store/taskStore'
import { TaskStatus } from '../types'
import type { DossierResponse } from '../types'

const ELIGIBLE_STATUSES: TaskStatus[] = [TaskStatus.READY_FOR_REVIEW, TaskStatus.ESCALATED]

export default function ReportCentre() {
  const { currentTask } = useTaskStore()
  const [generating, setGenerating] = useState(false)
  const [dossier, setDossier] = useState<DossierResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function handleGenerate() {
    if (!currentTask) return
    setGenerating(true)
    setError(null)
    try {
      const result = await dossierApi.generate(currentTask.id)
      setDossier(result)
    } catch (err: unknown) {
      setError(extractApiError(err, 'Failed to generate dossier'))
    } finally {
      setGenerating(false)
    }
  }

  if (!currentTask) {
    return (
      <Layout pageTitle="Report Centre">
        <div className="flex flex-col items-center justify-center gap-3 py-24 text-slate-500">
          <FileText size={36} />
          <p className="text-base font-medium">No task selected</p>
          <p className="text-sm">Select a task from the Dashboard to generate a report.</p>
        </div>
      </Layout>
    )
  }

  const canGenerate = ELIGIBLE_STATUSES.includes(currentTask.status)

  return (
    <Layout pageTitle="Report Centre">
      <div className="mx-auto max-w-2xl space-y-6">
        {/* Disclaimer */}
        <div className="flex gap-3 rounded-xl border border-amber-500/40 bg-amber-500/5 px-5 py-4">
          <AlertTriangle size={20} className="mt-0.5 shrink-0 text-amber-400" />
          <p className="text-sm font-medium text-amber-200 leading-relaxed">
            This is a preliminary dossier. It does not constitute professional certification,
            safety approval, or legal authorisation.
          </p>
        </div>

        {/* Task info */}
        <div className="rounded-xl border border-slate-border bg-navy-800 px-5 py-4 space-y-3">
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="text-xs font-semibold uppercase tracking-widest text-slate-400">
                Task
              </p>
              <p className="mt-1 text-sm font-medium text-white">{currentTask.title}</p>
              <p className="text-xs text-slate-400 mt-0.5">Worker: {currentTask.worker_id}</p>
            </div>
            <StatusBadge status={currentTask.status} />
          </div>

          {!canGenerate && (
            <div className="rounded-lg border border-slate-border bg-navy-900 px-4 py-3">
              <p className="text-xs text-slate-400">
                Dossier generation is available when the task reaches{' '}
                <span className="font-semibold text-accent-teal">Ready for Review</span> or{' '}
                <span className="font-semibold text-red-400">Escalated</span> status.
                Current status:{' '}
                <span className="font-semibold text-white">{currentTask.status}</span>.
              </p>
            </div>
          )}
        </div>

        {/* Error */}
        {error && <ErrorMessage message={error} />}

        {/* Generate button */}
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <button
            onClick={handleGenerate}
            disabled={!canGenerate || generating}
            className="flex items-center justify-center gap-2 rounded-lg bg-accent-teal px-6 py-3 text-sm font-medium text-navy-900 hover:bg-teal-500 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            {generating ? (
              <>
                <LoadingSpinner delay={0} size={16} label="" />
                Generating…
              </>
            ) : (
              <>
                <FileText size={16} />
                Generate Dossier
              </>
            )}
          </button>

          {/* Download button — shown after generation */}
          {dossier && (
            <a
              href={dossierApi.downloadUrl(currentTask.id)}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center justify-center gap-2 rounded-lg border border-accent-blue bg-accent-blue/10 px-6 py-3 text-sm font-medium text-accent-blue-light hover:bg-accent-blue/20 transition-colors"
            >
              <Download size={16} />
              Download PDF
            </a>
          )}
        </div>

        {/* Dossier details */}
        {dossier && (
          <div className="rounded-xl border border-green-500/30 bg-green-500/5 px-5 py-4 space-y-2">
            <div className="flex items-center gap-2">
              <FileText size={16} className="text-green-400" />
              <p className="text-sm font-semibold text-green-300">Dossier Generated</p>
            </div>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
              <dt className="text-slate-400">Dossier ID</dt>
              <dd className="text-white font-mono">{dossier.dossier_id}</dd>
              <dt className="text-slate-400">Generated At</dt>
              <dd className="text-white">
                {new Date(dossier.generated_at).toLocaleString()}
              </dd>
            </dl>
          </div>
        )}
      </div>
    </Layout>
  )
}
