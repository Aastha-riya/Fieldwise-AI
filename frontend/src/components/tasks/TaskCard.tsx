import { type Task, type ChecklistItem } from '../../types'
import { User, Calendar } from 'lucide-react'
import TaskStatusBadge from './TaskStatusBadge'

interface TaskCardProps {
  task: Task
  checklistItems?: ChecklistItem[]
  onClick?: () => void
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

export default function TaskCard({ task, checklistItems = [], onClick }: TaskCardProps) {
  const total = checklistItems.length
  const completed = checklistItems.filter(
    (item) => item.status === 'PASS' || item.status === 'FAIL',
  ).length
  const pct = total > 0 ? Math.round((completed / total) * 100) : 0

  return (
    <div
      role={onClick ? 'button' : undefined}
      tabIndex={onClick ? 0 : undefined}
      onClick={onClick}
      onKeyDown={onClick ? (e) => e.key === 'Enter' && onClick() : undefined}
      className={[
        'rounded-xl border border-slate-border bg-navy-800 p-4 flex flex-col gap-3',
        onClick ? 'cursor-pointer hover:border-accent-blue/50 hover:bg-slate-800 transition-colors focus:outline-none focus:ring-2 focus:ring-accent-blue/50' : '',
      ].join(' ')}
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-2">
        <h3 className="text-sm font-semibold text-white leading-snug line-clamp-2">
          {task.title}
        </h3>
        <TaskStatusBadge status={task.status} className="shrink-0" />
      </div>

      {/* Meta */}
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-400">
        <span className="flex items-center gap-1">
          <User size={12} />
          {task.worker_id}
        </span>
        <span className="flex items-center gap-1">
          <Calendar size={12} />
          {formatDate(task.created_at)}
        </span>
      </div>

      {/* Progress bar */}
      {total > 0 && (
        <div className="space-y-1">
          <div className="flex justify-between text-xs text-slate-400">
            <span>Checklist progress</span>
            <span>
              {completed}/{total} ({pct}%)
            </span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-slate-700 overflow-hidden">
            <div
              className="h-full rounded-full bg-accent-teal transition-[width] duration-500"
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
      )}
    </div>
  )
}
