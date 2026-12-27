import { type AgentEvent } from '../../types'

interface TimelineEventProps {
  event: AgentEvent
}

/** Map event types to accent colours */
function eventTypeStyle(eventType: string): string {
  if (eventType.includes('ERROR') || eventType.includes('FAIL') || eventType.includes('REJECTED')) {
    return 'bg-red-500/15 text-red-300'
  }
  if (eventType.includes('ESCALAT')) {
    return 'bg-orange-500/15 text-orange-300'
  }
  if (eventType.includes('PASS') || eventType.includes('COMPLET') || eventType.includes('READY')) {
    return 'bg-green-500/15 text-green-300'
  }
  if (eventType.includes('TOOL')) {
    return 'bg-accent-blue/15 text-accent-blue-light'
  }
  return 'bg-slate-700 text-slate-300'
}

function formatTimestamp(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    year:   'numeric',
    month:  'short',
    day:    'numeric',
    hour:   '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

export default function TimelineEvent({ event }: TimelineEventProps) {
  return (
    <div className="flex gap-3">
      {/* Timeline dot + line */}
      <div className="flex flex-col items-center">
        <div className="mt-1 h-2.5 w-2.5 shrink-0 rounded-full bg-accent-teal ring-2 ring-navy-900" />
        <div className="flex-1 w-px bg-slate-border" />
      </div>

      {/* Content */}
      <div className="pb-5 min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2 mb-1">
          <span
            className={`rounded-full px-2 py-0.5 text-xs font-medium ${eventTypeStyle(event.event_type)}`}
          >
            {event.event_type}
          </span>
          {event.tool_name && (
            <span className="text-xs text-slate-500 font-mono">{event.tool_name}</span>
          )}
        </div>

        <p className="text-sm text-slate-200 leading-snug">{event.description}</p>

        <p className="mt-1 text-xs text-slate-500">{formatTimestamp(event.created_at)}</p>
      </div>
    </div>
  )
}
