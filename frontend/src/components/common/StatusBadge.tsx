import { TaskStatus } from '../../types'

interface StatusBadgeProps {
  status: TaskStatus | string
  className?: string
}

const STATUS_STYLES: Record<string, string> = {
  [TaskStatus.CREATED]:             'bg-slate-700 text-slate-300',
  [TaskStatus.IN_PROGRESS]:         'bg-blue-500/15 text-blue-300',
  [TaskStatus.NEEDS_EVIDENCE]:      'bg-amber-500/15 text-amber-300',
  [TaskStatus.NEEDS_CLARIFICATION]: 'bg-orange-500/15 text-orange-300',
  [TaskStatus.READY_FOR_REVIEW]:    'bg-teal-500/15 text-teal-300',
  [TaskStatus.COMPLETED]:           'bg-green-500/15 text-green-300',
  [TaskStatus.ESCALATED]:           'bg-red-500/15 text-red-300',
}

const STATUS_LABELS: Record<string, string> = {
  [TaskStatus.CREATED]:             'Created',
  [TaskStatus.IN_PROGRESS]:         'In Progress',
  [TaskStatus.NEEDS_EVIDENCE]:      'Needs Evidence',
  [TaskStatus.NEEDS_CLARIFICATION]: 'Needs Clarification',
  [TaskStatus.READY_FOR_REVIEW]:    'Ready for Review',
  [TaskStatus.COMPLETED]:           'Completed',
  [TaskStatus.ESCALATED]:           'Escalated',
}

export default function StatusBadge({ status, className = '' }: StatusBadgeProps) {
  const style = STATUS_STYLES[status] ?? 'bg-slate-700 text-slate-300'
  const label = STATUS_LABELS[status] ?? status

  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${style} ${className}`}
    >
      {label}
    </span>
  )
}
