import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { Play, Mic, Image as ImageIcon, FileText } from 'lucide-react'
import Layout from '../components/layout/Layout'
import LoadingSpinner from '../components/common/LoadingSpinner'
import ErrorMessage from '../components/common/ErrorMessage'
import ChecklistProgress from '../components/checklist/ChecklistProgress'
import ChecklistItem from '../components/checklist/ChecklistItem'
import ImageThumbnail from '../components/evidence/ImageThumbnail'
import AgentTimeline from '../components/timeline/AgentTimeline'
import { tasksApi } from '../api/tasks'
import { evidenceApi } from '../api/evidence'
import { eventsApi } from '../api/events'
import { extractApiError } from '../api/client'
import { useTaskStore } from '../store/taskStore'
import { TaskStatus, EvidenceSourceType } from '../types'

type Tab = 'voice' | 'images' | 'documents'

export default function TaskWorkspace() {
  const { id } = useParams<{ id: string }>()
  const taskId = id ? parseInt(id, 10) : null
  const navigate = useNavigate()

  const {
    currentTask,
    setCurrentTask,
    checklist,
    setChecklist,
    evidence,
    setEvidence,
    events,
    appendEvents,
  } = useTaskStore()

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [activeTab, setActiveTab] = useState<Tab>('voice')

  // Voice tab state
  const [transcript, setTranscript] = useState('')
  const [language, setLanguage] = useState('en-US')
  const [voiceItemKey, setVoiceItemKey] = useState('')
  const [submittingVoice, setSubmittingVoice] = useState(false)
  const [voiceError, setVoiceError] = useState<string | null>(null)
  const [voiceSuccess, setVoiceSuccess] = useState<string | null>(null)

  // Images tab state
  const [imageFiles, setImageFiles] = useState<File[]>([])
  const [imageItemKey, setImageItemKey] = useState('')
  const [uploadingImages, setUploadingImages] = useState(false)
  const [imageError, setImageError] = useState<string | null>(null)
  const [imageNotice, setImageNotice] = useState<string | null>(null)

  // Documents tab state
  const [docFile, setDocFile] = useState<File | null>(null)
  const [docItemKey, setDocItemKey] = useState('')
  const [uploadingDoc, setUploadingDoc] = useState(false)
  const [docError, setDocError] = useState<string | null>(null)
  const [docSuccess, setDocSuccess] = useState<string | null>(null)

  // Starting task
  const [starting, setStarting] = useState(false)

  useEffect(() => {
    if (!taskId) {
      navigate('/')
      return
    }

    async function load() {
      setLoading(true)
      setError(null)
      try {
        const [taskDetail, checklistItems, taskEvents] = await Promise.all([
          tasksApi.get(taskId!),
          tasksApi.checklist(taskId!),
          eventsApi.poll(taskId!),
        ])
        setCurrentTask(taskDetail)
        setChecklist(checklistItems)
        setEvidence(taskDetail.evidence_records ?? [])
        appendEvents(taskEvents)
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : 'Failed to load task'
        setError(msg)
      } finally {
        setLoading(false)
      }
    }
    load()
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [taskId])

  async function refreshTaskData(targetTaskId: number) {
    const [taskDetail, checklistItems, taskEvents] = await Promise.all([
      tasksApi.get(targetTaskId),
      tasksApi.checklist(targetTaskId),
      eventsApi.poll(targetTaskId),
    ])
    setCurrentTask(taskDetail)
    setChecklist(checklistItems)
    setEvidence(taskDetail.evidence_records ?? [])
    appendEvents(taskEvents)
  }

  async function handleStart() {
    if (!taskId || !currentTask) return
    setStarting(true)
    setError(null)
    try {
      const updated = await tasksApi.start(taskId)
      setCurrentTask({ ...currentTask, status: updated.status })
      const taskEvents = await eventsApi.poll(taskId)
      appendEvents(taskEvents)
    } catch (err: unknown) {
      setError(extractApiError(err, 'Failed to start task'))
    } finally {
      setStarting(false)
    }
  }

  async function handleVoiceSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!taskId || !transcript.trim()) return
    setSubmittingVoice(true)
    setVoiceError(null)
    setVoiceSuccess(null)
    try {
      await evidenceApi.addObservation(taskId, {
        original_transcript: transcript.trim(),
        language,
        source: 'MANUAL',
        ...(voiceItemKey ? { checklist_item_key: voiceItemKey } : {}),
      })
      setTranscript('')
      setVoiceSuccess('Observation recorded successfully.')
      await refreshTaskData(taskId)
    } catch (err: unknown) {
      setVoiceError(extractApiError(err, 'Failed to submit observation'))
    } finally {
      setSubmittingVoice(false)
    }
  }

  async function handleImageUpload() {
    if (!taskId || imageFiles.length === 0 || !imageItemKey) return
    setUploadingImages(true)
    setImageError(null)
    setImageNotice(null)
    try {
      const results = await evidenceApi.uploadImages(taskId, imageFiles, imageItemKey)
      const blurred = results.filter((r) => r.quality_status === 'BLURRED')
      if (blurred.length > 0) {
        setImageNotice(
          blurred[0].action ?? `${blurred.length} image(s) detected as blurred. Please retake.`
        )
      } else {
        setImageNotice(`${results.length} image(s) uploaded and queued for analysis.`)
      }
      setImageFiles([])
      await refreshTaskData(taskId)
    } catch (err: unknown) {
      setImageError(extractApiError(err, 'Failed to upload images'))
    } finally {
      setUploadingImages(false)
    }
  }

  async function handleDocUpload() {
    if (!taskId || !docFile || !docItemKey) return
    setUploadingDoc(true)
    setDocError(null)
    setDocSuccess(null)
    try {
      await evidenceApi.uploadDocument(taskId, docFile, docItemKey)
      setDocSuccess(`Document "${docFile.name}" uploaded and queued for extraction.`)
      setDocFile(null)
      await refreshTaskData(taskId)
    } catch (err: unknown) {
      setDocError(extractApiError(err, 'Failed to upload document'))
    } finally {
      setUploadingDoc(false)
    }
  }

  const imageEvidence = evidence.filter((e) => e.source_type === EvidenceSourceType.IMAGE)
  const checklistKeys = checklist.map((c) => c.item_key)

  const TABS: { id: Tab; label: string; Icon: React.ElementType }[] = [
    { id: 'voice', label: 'Voice', Icon: Mic },
    { id: 'images', label: 'Images', Icon: ImageIcon },
    { id: 'documents', label: 'Documents', Icon: FileText },
  ]

  if (loading) {
    return (
      <Layout pageTitle="Task Workspace">
        <div className="flex justify-center py-16">
          <LoadingSpinner label="Loading task…" />
        </div>
      </Layout>
    )
  }

  if (error) {
    return (
      <Layout pageTitle="Task Workspace">
        <ErrorMessage message={error} />
      </Layout>
    )
  }

  if (!currentTask) {
    return (
      <Layout pageTitle="Task Workspace">
        <div className="flex flex-col items-center justify-center py-20 text-slate-500">
          <p className="text-sm">Task not found.</p>
        </div>
      </Layout>
    )
  }

  return (
    <Layout pageTitle={`Task #${currentTask.id}: ${currentTask.title}`}>
      {/* Start button for CREATED tasks */}
      {currentTask.status === TaskStatus.CREATED && (
        <div className="mb-4 flex items-center gap-3 rounded-xl border border-accent-blue/30 bg-accent-blue/5 px-5 py-3">
          <Play size={16} className="text-accent-blue shrink-0" />
          <p className="flex-1 text-sm text-slate-300">
            This task hasn't started yet. Start it to begin collecting evidence.
          </p>
          <button
            onClick={handleStart}
            disabled={starting}
            className="rounded-lg bg-accent-blue px-4 py-2 text-sm font-medium text-white hover:bg-blue-600 disabled:opacity-50 transition-colors"
          >
            {starting ? 'Starting…' : 'Start Task'}
          </button>
        </div>
      )}

      {/* Three-column layout */}
      <div className="grid h-full grid-cols-1 gap-4 lg:grid-cols-[220px_1fr_260px]">
        {/* ── Left: Checklist ── */}
        <aside className="space-y-3 overflow-y-auto">
          <h2 className="text-xs font-semibold uppercase tracking-widest text-slate-400">
            Checklist
          </h2>
          <ChecklistProgress items={checklist} />
          <div className="space-y-2 mt-2">
            {checklist.map((item) => (
              <ChecklistItem key={item.id} item={item} />
            ))}
            {checklist.length === 0 && (
              <p className="text-sm text-slate-500">No checklist items yet.</p>
            )}
          </div>
        </aside>

        {/* ── Centre: Evidence Tabs ── */}
        <div className="flex flex-col rounded-xl border border-slate-border bg-navy-800 overflow-hidden">
          {/* Tab bar */}
          <div className="flex border-b border-slate-border">
            {TABS.map(({ id: tabId, label, Icon }) => (
              <button
                key={tabId}
                onClick={() => setActiveTab(tabId)}
                className={[
                  'flex items-center gap-2 px-5 py-3 text-sm font-medium transition-colors border-b-2 -mb-px',
                  activeTab === tabId
                    ? 'border-accent-teal text-accent-teal'
                    : 'border-transparent text-slate-400 hover:text-white',
                ].join(' ')}
              >
                <Icon size={15} />
                {label}
              </button>
            ))}
          </div>

          {/* Tab content */}
          <div className="flex-1 overflow-y-auto p-4">
            {/* Voice tab */}
            {activeTab === 'voice' && (
              <form onSubmit={handleVoiceSubmit} className="space-y-3">
                {voiceError && <ErrorMessage message={voiceError} />}
                {voiceSuccess && (
                  <p className="rounded-lg border border-green-500/30 bg-green-500/10 px-3 py-2 text-xs text-green-300">
                    {voiceSuccess}
                  </p>
                )}
                <div className="space-y-1.5">
                  <label className="block text-xs font-medium text-slate-400">Language</label>
                  <select
                    value={language}
                    onChange={(e) => setLanguage(e.target.value)}
                    className="w-full rounded-lg border border-slate-border bg-navy-900 px-3 py-2 text-sm text-white focus:border-accent-blue focus:outline-none"
                  >
                    <option value="en-US">English (en-US)</option>
                    <option value="hi-IN">Hindi (hi-IN)</option>
                  </select>
                </div>
                <div className="space-y-1.5">
                  <label className="block text-xs font-medium text-slate-400">
                    Checklist Item (optional)
                  </label>
                  <select
                    value={voiceItemKey}
                    onChange={(e) => setVoiceItemKey(e.target.value)}
                    className="w-full rounded-lg border border-slate-border bg-navy-900 px-3 py-2 text-sm text-white focus:border-accent-blue focus:outline-none"
                  >
                    <option value="">— None —</option>
                    {checklist.map((c) => (
                      <option key={c.item_key} value={c.item_key}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <label className="block text-xs font-medium text-slate-400">
                    Observation / Transcript
                  </label>
                  <textarea
                    value={transcript}
                    onChange={(e) => setTranscript(e.target.value)}
                    rows={5}
                    placeholder="Enter or paste the worker's observation here…"
                    className="w-full resize-none rounded-lg border border-slate-border bg-navy-900 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-accent-blue focus:outline-none focus:ring-1 focus:ring-accent-blue"
                  />
                </div>
                <button
                  type="submit"
                  disabled={submittingVoice || !transcript.trim()}
                  className="w-full rounded-lg bg-accent-teal px-4 py-2 text-sm font-medium text-navy-900 hover:bg-teal-500 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  {submittingVoice ? 'Submitting…' : 'Submit Observation'}
                </button>
              </form>
            )}

            {/* Images tab */}
            {activeTab === 'images' && (
              <div className="space-y-4">
                {imageError && <ErrorMessage message={imageError} />}
                {imageNotice && (
                  <p className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
                    {imageNotice}
                  </p>
                )}
                <div className="space-y-1.5">
                  <label className="block text-xs font-medium text-slate-400">
                    Checklist Item <span className="text-red-400">*</span>
                  </label>
                  <select
                    value={imageItemKey}
                    onChange={(e) => setImageItemKey(e.target.value)}
                    className="w-full rounded-lg border border-slate-border bg-navy-900 px-3 py-2 text-sm text-white focus:border-accent-blue focus:outline-none"
                  >
                    <option value="">— Select item —</option>
                    {checklistKeys.map((key) => {
                      const item = checklist.find((c) => c.item_key === key)
                      return (
                        <option key={key} value={key}>
                          {item?.label ?? key}
                        </option>
                      )
                    })}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <label className="block text-xs font-medium text-slate-400">
                    Images (max 10)
                  </label>
                  <input
                    type="file"
                    accept="image/*"
                    multiple
                    onChange={(e) => {
                      const files = Array.from(e.target.files ?? []).slice(0, 10)
                      setImageFiles(files)
                    }}
                    className="w-full rounded-lg border border-slate-border bg-navy-900 px-3 py-2 text-sm text-slate-300 file:mr-3 file:rounded file:border-0 file:bg-slate-700 file:px-2.5 file:py-1 file:text-xs file:text-white hover:file:bg-slate-600"
                  />
                  {imageFiles.length > 0 && (
                    <p className="text-xs text-slate-400">{imageFiles.length} file(s) selected</p>
                  )}
                </div>
                <button
                  onClick={handleImageUpload}
                  disabled={uploadingImages || imageFiles.length === 0 || !imageItemKey}
                  className="w-full rounded-lg bg-accent-blue px-4 py-2 text-sm font-medium text-white hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  {uploadingImages ? 'Uploading…' : 'Upload Images'}
                </button>

                {/* Image grid */}
                {imageEvidence.length > 0 && (
                  <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
                    {imageEvidence.map((rec) => (
                      <ImageThumbnail
                        key={rec.id}
                        src={rec.file_path ? evidenceApi.fileUrl(currentTask.id, rec.id) : rec.original_ref}
                        qualityStatus={rec.quality_status}
                        confidence={rec.confidence}
                        className="aspect-square"
                      />
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Documents tab */}
            {activeTab === 'documents' && (
              <div className="space-y-4">
                {docError && <ErrorMessage message={docError} />}
                {docSuccess && (
                  <p className="rounded-lg border border-green-500/30 bg-green-500/10 px-3 py-2 text-xs text-green-300">
                    {docSuccess}
                  </p>
                )}
                <div className="space-y-1.5">
                  <label className="block text-xs font-medium text-slate-400">
                    Checklist Item <span className="text-red-400">*</span>
                  </label>
                  <select
                    value={docItemKey}
                    onChange={(e) => setDocItemKey(e.target.value)}
                    className="w-full rounded-lg border border-slate-border bg-navy-900 px-3 py-2 text-sm text-white focus:border-accent-blue focus:outline-none"
                  >
                    <option value="">— Select item —</option>
                    {checklist.map((c) => (
                      <option key={c.item_key} value={c.item_key}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <label className="block text-xs font-medium text-slate-400">Document File</label>
                  <input
                    type="file"
                    accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                    onChange={(e) => setDocFile(e.target.files?.[0] ?? null)}
                    className="w-full rounded-lg border border-slate-border bg-navy-900 px-3 py-2 text-sm text-slate-300 file:mr-3 file:rounded file:border-0 file:bg-slate-700 file:px-2.5 file:py-1 file:text-xs file:text-white hover:file:bg-slate-600"
                  />
                  {docFile && (
                    <p className="text-xs text-slate-400 truncate">{docFile.name}</p>
                  )}
                </div>
                <button
                  onClick={handleDocUpload}
                  disabled={uploadingDoc || !docFile || !docItemKey}
                  className="w-full rounded-lg bg-accent-blue px-4 py-2 text-sm font-medium text-white hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  {uploadingDoc ? 'Uploading…' : 'Upload Document'}
                </button>
              </div>
            )}
          </div>
        </div>

        {/* ── Right: Agent Timeline ── */}
        <aside className="overflow-y-auto space-y-3">
          <h2 className="text-xs font-semibold uppercase tracking-widest text-slate-400">
            Agent Timeline
          </h2>
          <div className="rounded-xl border border-slate-border bg-navy-800 p-3">
            <AgentTimeline events={events} />
          </div>
        </aside>
      </div>
    </Layout>
  )
}
