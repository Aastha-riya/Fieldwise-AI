import { AlertTriangle, CheckCircle2 } from 'lucide-react'
import { type Contradiction } from '../../types'

interface ContradictionCardProps {
  contradiction: Contradiction
}

const SOURCE_LABEL: Record<string, string> = {
  IMAGE:    'Image',
  DOCUMENT: 'Document',
  VOICE:    'Voice',
  MANUAL:   'Manual',
}

export default function ContradictionCard({ contradiction }: ContradictionCardProps) {
  const { field_name, value_1, source_type_1, value_2, source_type_2, resolved } = contradiction

  return (
    <div
      className={[
        'rounded-xl border p-4 space-y-3',
        resolved
          ? 'border-slate-border bg-navy-800 opacity-60'
          : 'border-orange-500/40 bg-orange-500/5',
      ].join(' ')}
    >
      {/* Header */}
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          {resolved ? (
            <CheckCircle2 size={16} className="text-green-400 shrink-0" />
          ) : (
            <AlertTriangle size={16} className="text-orange-400 shrink-0" />
          )}
          <h4 className="text-sm font-semibold text-white capitalize">
            {field_name.replace(/_/g, ' ')}
          </h4>
        </div>
        {resolved && (
          <span className="rounded-full bg-green-500/15 px-2.5 py-0.5 text-xs text-green-300 font-medium">
            Resolved
          </span>
        )}
      </div>

      {/* Two-column comparison */}
      <div className="grid grid-cols-2 gap-3">
        {/* Left: value_1 */}
        <div className="rounded-lg bg-navy-900 p-3 space-y-1">
          <p className="text-xs text-slate-400 uppercase tracking-wide">
            {SOURCE_LABEL[source_type_1] ?? source_type_1}
          </p>
          <p
            className={[
              'text-sm font-medium break-words',
              resolved ? 'line-through text-slate-500' : 'text-white',
            ].join(' ')}
          >
            {value_1}
          </p>
        </div>

        {/* Right: value_2 */}
        <div className="rounded-lg bg-navy-900 p-3 space-y-1">
          <p className="text-xs text-slate-400 uppercase tracking-wide">
            {SOURCE_LABEL[source_type_2] ?? source_type_2}
          </p>
          <p
            className={[
              'text-sm font-medium break-words',
              resolved ? 'line-through text-slate-500' : 'text-white',
            ].join(' ')}
          >
            {value_2}
          </p>
        </div>
      </div>
    </div>
  )
}
