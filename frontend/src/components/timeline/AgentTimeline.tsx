import { Activity } from 'lucide-react'
import { type AgentEvent } from '../../types'
import TimelineEvent from './TimelineEvent'

interface AgentTimelineProps {
  events: AgentEvent[]
}

export default function AgentTimeline({ events }: AgentTimelineProps) {
  if (events.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-2 py-10 text-slate-500">
        <Activity size={28} />
        <p className="text-sm">No activity yet</p>
      </div>
    )
  }

  // Reverse-chronological order
  const sorted = [...events].sort((a, b) => b.id - a.id)

  return (
    <div className="space-y-0">
      {sorted.map((event) => (
        <TimelineEvent key={event.id} event={event} />
      ))}
    </div>
  )
}
