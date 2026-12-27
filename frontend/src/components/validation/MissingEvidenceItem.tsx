import { AlertCircle, FileText, Image, Mic, PenLine } from 'lucide-react'
import { EvidenceSourceType, type ChecklistItem } from '../../types'

interface MissingEvidenceItemProps {
  item: ChecklistItem
}

const EVIDENCE_ICONS: Record<EvidenceSourceType, React.ElementType> = {
  [EvidenceSourceType.DOCUMENT]: FileText,
  [EvidenceSourceType.IMAGE]:    Image,
  [EvidenceSourceType.VOICE]:    Mic,
  [EvidenceSourceType.MANUAL]:   PenLine,
}

export default function MissingEvidenceItem({ item }: MissingEvidenceItemProps) {
  const EvidenceIcon = EVIDENCE_ICONS[item.evidence_type] ?? FileText

  return (
    <div className="flex items-start gap-3 rounded-lg border border-red-500/30 bg-red-500/5 px-4 py-3">
      <AlertCircle size={18} className="mt-0.5 shrink-0 text-red-400" />

      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium text-white">{item.label}</p>

        <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-xs">
          {/* Evidence type */}
          <span className="flex items-center gap-1 text-slate-400">
            <EvidenceIcon size={11} />
            {item.evidence_type}
          </span>

          {/* Mandatory indicator */}
          {item.mandatory && (
            <span className="text-red-400 font-medium">Required</span>
          )}
        </div>
      </div>

      {/* Missing label */}
      <span className="shrink-0 rounded-full bg-red-500/15 px-2.5 py-0.5 text-xs font-medium text-red-400">
        No evidence submitted
      </span>
    </div>
  )
}
