import { useState } from 'react'
import { CheckCircle2, X, Info } from 'lucide-react'

// ─── Props ────────────────────────────────────────────────────────────────

export interface TranscriptEditorProps {
  /** The original transcript produced by the speech engine. Never mutated. */
  originalTranscript: string
  /**
   * Called on submission with both the untouched original and the (possibly
   * edited) text the worker confirmed. The backend stores both separately;
   * the edited text is used for downstream processing.
   */
  onSubmit: (original: string, edited: string) => void
  /** Optional cancel handler. When supplied a Cancel button is shown. */
  onCancel?: () => void
  className?: string
}

// ─── Component ────────────────────────────────────────────────────────────

export default function TranscriptEditor({
  originalTranscript,
  onSubmit,
  onCancel,
  className = '',
}: TranscriptEditorProps) {
  const [editedText, setEditedText] = useState(originalTranscript)

  const handleSubmit = () => {
    // Always pass the original transcript and the current edited value.
    onSubmit(originalTranscript, editedText.trim() || originalTranscript)
  }

  const hasEdits = editedText.trim() !== originalTranscript.trim()

  return (
    <div
      className={`rounded-xl border border-slate-border bg-navy-800 p-5 ${className}`}
      aria-label="Transcript editor"
    >
      {/* ── Heading ────────────────────────────────────────────────────── */}
      <h3 className="mb-1 text-sm font-semibold text-white">Review transcript</h3>
      <p className="mb-4 text-xs text-slate-400">
        Edit the transcript if needed, then submit. Both the original speech and your
        edited version are stored separately.
      </p>

      {/* ── Dual-storage notice ────────────────────────────────────────── */}
      <div className="mb-4 flex items-start gap-2 rounded-lg border border-accent-teal/30 bg-accent-teal/10 px-3 py-2.5">
        <Info size={14} className="mt-0.5 shrink-0 text-accent-teal" />
        <p className="text-xs text-teal-200/80 leading-relaxed">
          <span className="font-medium text-accent-teal-light">Dual storage: </span>
          the original transcript is preserved exactly as spoken. Any edits you make
          are saved alongside it. The edited version is used for all downstream
          processing, while the original remains in the audit trail.
        </p>
      </div>

      {/* ── Original transcript (read-only reference) ──────────────────── */}
      {hasEdits && (
        <div className="mb-3">
          <p className="mb-1 text-xs font-medium text-slate-400">Original (spoken)</p>
          <div className="rounded-lg border border-slate-border bg-navy-900 px-3 py-2 text-xs text-slate-400 italic select-none">
            {originalTranscript || <span className="text-slate-600">No transcript</span>}
          </div>
        </div>
      )}

      {/* ── Editable textarea ──────────────────────────────────────────── */}
      <div className="mb-4">
        <label
          htmlFor="transcript-editor-textarea"
          className="mb-1 block text-xs font-medium text-slate-400"
        >
          {hasEdits ? 'Edited version' : 'Transcript'}
        </label>
        <textarea
          id="transcript-editor-textarea"
          rows={5}
          value={editedText}
          onChange={(e) => setEditedText(e.target.value)}
          aria-label="Edit transcript"
          className="w-full resize-y rounded-lg border border-slate-border bg-navy-900 px-3 py-2.5 text-sm text-white placeholder-slate-500 focus:border-accent-blue focus:outline-none focus:ring-1 focus:ring-accent-blue transition-colors"
        />
        {hasEdits && (
          <p className="mt-1 text-xs text-accent-teal">
            Transcript has been edited — both versions will be stored.
          </p>
        )}
      </div>

      {/* ── Action buttons ─────────────────────────────────────────────── */}
      <div className="flex flex-wrap items-center gap-2">
        <button
          onClick={handleSubmit}
          disabled={!editedText.trim()}
          aria-label="Submit transcript"
          className="flex items-center gap-2 rounded-lg bg-accent-blue px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-accent-blue-light disabled:cursor-not-allowed disabled:opacity-40 focus:outline-none focus:ring-2 focus:ring-accent-blue focus:ring-offset-2 focus:ring-offset-navy-800"
        >
          <CheckCircle2 size={15} />
          Submit observation
        </button>

        {onCancel && (
          <button
            onClick={onCancel}
            aria-label="Cancel editing"
            className="flex items-center gap-2 rounded-lg border border-slate-border bg-transparent px-4 py-2 text-sm font-medium text-slate-300 transition-colors hover:border-slate-500 hover:text-white focus:outline-none focus:ring-2 focus:ring-slate-500 focus:ring-offset-2 focus:ring-offset-navy-800"
          >
            <X size={15} />
            Cancel
          </button>
        )}
      </div>
    </div>
  )
}
