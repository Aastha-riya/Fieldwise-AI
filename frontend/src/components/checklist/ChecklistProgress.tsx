import { type ChecklistItem } from '../../types'

interface ChecklistProgressProps {
  items: ChecklistItem[]
  className?: string
}

export default function ChecklistProgress({ items, className = '' }: ChecklistProgressProps) {
  const total = items.length
  const completed = items.filter((i) => i.status === 'PASS' || i.status === 'FAIL').length
  const pct = total > 0 ? Math.round((completed / total) * 100) : 0

  return (
    <div className={`space-y-2 ${className}`}>
      {/* Counts */}
      <div className="flex items-center justify-between text-sm">
        <span className="font-medium text-white">
          {completed} <span className="text-slate-400">of</span> {total} items complete
        </span>
        <span
          className={[
            'font-semibold tabular-nums',
            pct === 100 ? 'text-green-400' : pct > 0 ? 'text-accent-teal' : 'text-slate-400',
          ].join(' ')}
        >
          {pct}%
        </span>
      </div>

      {/* Bar */}
      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-700">
        <div
          className={[
            'h-full rounded-full transition-[width] duration-500',
            pct === 100 ? 'bg-green-500' : 'bg-accent-teal',
          ].join(' ')}
          style={{ width: `${pct}%` }}
          role="progressbar"
          aria-valuenow={completed}
          aria-valuemin={0}
          aria-valuemax={total}
          aria-label={`${completed} of ${total} checklist items complete`}
        />
      </div>
    </div>
  )
}
