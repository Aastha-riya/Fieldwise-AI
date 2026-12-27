import {
  Clock,
  Loader2,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  HelpCircle,
  FileText,
  Image,
  Mic,
  PenLine,
} from 'lucide-react'
import { ChecklistItemStatus, EvidenceSourceType, type ChecklistItem } from '../../types'

interface ChecklistItemProps {
  item: ChecklistItem
  className?: string
}

// Status icon + colour
const STATUS_CONFIG: Record<
  ChecklistItemStatus,
  { icon: React.ElementType; colour: string; label: string }
> = {
  [ChecklistItemStatus.PENDING]:        { icon: Clock,         colour: 'text-slate-400',  label: 'Pending' },
  [ChecklistItemStatus.IN_PROGRESS]:    { icon: Loader2,       colour: 'text-blue-400',   label: 'In Progress' },
  [ChecklistItemStatus.NEEDS_EVIDENCE]: { icon: AlertTriangle, colour: 'text-amber-400',  label: 'Needs Evidence' },
  [ChecklistItemStatus.PASS]:           { icon: CheckCircle2,  colour: 'text-green-400',  label: 'Pass' },
  [ChecklistItemStatus.FAIL]:           { icon: XCircle,       colour: 'text-red-400',    label: 'Fail' },
  [ChecklistItemStatus.UNVERIFIED]:     { icon: HelpCircle,    colour: 'text-amber-300',  label: 'Unverified' },
}

const EVIDENCE_ICONS: Record<EvidenceSourceType, React.ElementType> = {
  [EvidenceSourceType.DOCUMENT]: FileText,
  [EvidenceSourceType.IMAGE]:    Image,
  [EvidenceSourceType.VOICE]:    Mic,
  [EvidenceSourceType.MANUAL]:   PenLine,
}

export default function ChecklistItem({ item, className = '' }: ChecklistItemProps) {
  const statusCfg = STATUS_CONFIG[item.status] ?? STATUS_CONFIG[ChecklistItemStatus.PENDING]
  const StatusIcon = statusCfg.icon
  const EvidenceIcon = EVIDENCE_ICONS[item.evidence_type] ?? FileText

  return (
    <div
      className={`flex items-start gap-3 rounded-lg border border-slate-border bg-navy-800 px-4 py-3 ${className}`}
    >
      {/* Status icon */}
      <StatusIcon
        size={18}
        className={`mt-0.5 shrink-0 ${statusCfg.colour} ${item.status === ChecklistItemStatus.IN_PROGRESS ? 'animate-spin' : ''}`}
        aria-label={statusCfg.label}
      />

      {/* Label + meta */}
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium text-white leading-snug">{item.label}</p>

        <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-xs text-slate-400">
          {/* Evidence type */}
          <span className="flex items-center gap-1">
            <EvidenceIcon size={11} />
            {item.evidence_type}
          </span>

          {/* Mandatory indicator */}
          {item.mandatory && (
            <span className="text-red-400 font-medium">Required</span>
          )}
        </div>
      </div>

      {/* Order index */}
      <span className="shrink-0 text-xs text-slate-500 tabular-nums">#{item.order_index}</span>
    </div>
  )
}
