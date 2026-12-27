import { TaskStatus } from '../../types'
import StatusBadge from '../common/StatusBadge'

interface TaskStatusBadgeProps {
  status: TaskStatus | string
  className?: string
}

/**
 * Task-specific status badge — thin wrapper around StatusBadge
 * so task-related code has a semantically named import.
 */
export default function TaskStatusBadge({ status, className }: TaskStatusBadgeProps) {
  return <StatusBadge status={status} className={className} />
}
