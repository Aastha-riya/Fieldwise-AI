import { Images, FileText } from 'lucide-react'
import Layout from '../components/layout/Layout'
import ImageThumbnail from '../components/evidence/ImageThumbnail'
import DocumentListItem from '../components/evidence/DocumentListItem'
import { useTaskStore } from '../store/taskStore'
import { evidenceApi } from '../api/evidence'
import { EvidenceSourceType } from '../types'

export default function EvidenceCentre() {
  const { currentTask, evidence } = useTaskStore()

  if (!currentTask) {
    return (
      <Layout pageTitle="Evidence Centre">
        <div className="flex flex-col items-center justify-center gap-3 py-24 text-slate-500">
          <FileText size={36} />
          <p className="text-base font-medium">No task selected</p>
          <p className="text-sm">Select a task from the Dashboard to view its evidence.</p>
        </div>
      </Layout>
    )
  }

  const images = evidence.filter((r) => r.source_type === EvidenceSourceType.IMAGE)
  const documents = evidence.filter((r) => r.source_type === EvidenceSourceType.DOCUMENT)

  return (
    <Layout pageTitle="Evidence Centre">
      <div className="space-y-8">
        {/* Task header */}
        <div className="rounded-xl border border-slate-border bg-navy-800 px-5 py-4">
          <p className="text-xs font-semibold uppercase tracking-widest text-slate-400">
            Current Task
          </p>
          <p className="mt-1 text-sm font-medium text-white">{currentTask.title}</p>
          <p className="text-xs text-slate-400">Worker: {currentTask.worker_id}</p>
        </div>

        {/* Images section */}
        <section>
          <div className="mb-3 flex items-center gap-2">
            <Images size={16} className="text-accent-teal" />
            <h2 className="text-sm font-semibold text-white">Images</h2>
            <span className="rounded-full bg-slate-700 px-2 py-0.5 text-xs text-slate-400">
              {images.length}
            </span>
          </div>

          {images.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-border py-12 text-slate-500">
              <Images size={28} />
              <p className="mt-2 text-sm">No images submitted yet</p>
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5">
              {images.map((rec) => (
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
        </section>

        {/* Documents section */}
        <section>
          <div className="mb-3 flex items-center gap-2">
            <FileText size={16} className="text-accent-blue" />
            <h2 className="text-sm font-semibold text-white">Documents</h2>
            <span className="rounded-full bg-slate-700 px-2 py-0.5 text-xs text-slate-400">
              {documents.length}
            </span>
          </div>

          {documents.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-border py-12 text-slate-500">
              <FileText size={28} />
              <p className="mt-2 text-sm">No documents submitted yet</p>
            </div>
          ) : (
            <div className="space-y-2">
              {documents.map((rec) => (
                <DocumentListItem key={rec.id} record={rec} />
              ))}
            </div>
          )}
        </section>
      </div>
    </Layout>
  )
}
