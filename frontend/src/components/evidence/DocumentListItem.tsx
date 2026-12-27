import { FileText, Image, Mic, PenLine } from 'lucide-react'
import { EvidenceSourceType, type EvidenceRecord } from '../../types'
import ConfidenceBadge from '../common/ConfidenceBadge'

interface DocumentListItemProps {
  record: EvidenceRecord
  /** Optional label for the checklist item this document belongs to */
  checklistLabel?: string
}

const SOURCE_ICONS: Record<EvidenceSourceType, React.ElementType> = {
  [EvidenceSourceType.DOCUMENT]: FileText,
  [EvidenceSourceType.IMAGE]:    Image,
  [EvidenceSourceType.VOICE]:    Mic,
  [EvidenceSourceType.MANUAL]:   PenLine,
}

function filename(ref: string): string {
  return ref.split(/[\\/]/).pop() ?? ref
}

export default function DocumentListItem({ record, checklistLabel }: DocumentListItemProps) {
  const SourceIcon = SOURCE_ICONS[record.source_type] ?? FileText

  return (
    <div className="flex items-start gap-3 rounded-lg border border-slate-border bg-navy-800 px-4 py-3">
      {/* Source type icon */}
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-700 text-slate-300">
        <SourceIcon size={18} />
      </div>

      {/* File info */}
      <div className="min-w-0 flex-1 space-y-1">
        <p className="truncate text-sm font-medium text-white" title={record.original_ref}>
          {filename(record.original_ref)}
        </p>

        {checklistLabel && (
          <p className="text-xs text-slate-400 truncate">{checklistLabel}</p>
        )}

        {/* Confidence chip for extracted value */}
        <div className="flex flex-wrap gap-1.5 pt-0.5">
          <ConfidenceBadge confidence={record.confidence} />

          {record.extracted_value && (
            <span className="inline-flex items-center rounded-full bg-slate-700 px-2.5 py-0.5 text-xs text-slate-300 max-w-[180px] truncate">
              {record.extracted_value}
            </span>
          )}
        </div>
      </div>

      {/* Verification status chip */}
      <span
        className={[
          'shrink-0 rounded-full px-2 py-0.5 text-xs font-medium',
          record.verification_status === 'VERIFIED'    && 'bg-green-500/15 text-green-300',
          record.verification_status === 'UNVERIFIED'  && 'bg-amber-500/15 text-amber-300',
          record.verification_status === 'MISSING'     && 'bg-red-500/15 text-red-300',
          record.verification_status === 'CONFLICTING' && 'bg-orange-500/15 text-orange-300',
        ]
          .filter(Boolean)
          .join(' ')}
      >
        {record.verification_status}
      </span>
    </div>
  )
}
