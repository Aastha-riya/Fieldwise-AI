import { useState, useEffect, useRef } from 'react'
import { eventsApi } from '../api/events'
import type { AgentEvent } from '../types'

const POLL_INTERVAL_MS = 3000

export function useAgentEvents(taskId: number): { events: AgentEvent[]; error: string | null } {
  const [events, setEvents] = useState<AgentEvent[]>([])
  const [error, setError] = useState<string | null>(null)
  const sinceIdRef = useRef<number | undefined>(undefined)

  useEffect(() => {
    let cancelled = false

    const poll = async () => {
      try {
        const newEvents = await eventsApi.poll(taskId, sinceIdRef.current)
        if (cancelled) return

        if (newEvents.length > 0) {
          const maxId = Math.max(...newEvents.map(e => e.id))
          sinceIdRef.current = maxId
          setEvents(prev => [...prev, ...newEvents])
        }

        setError(null)
      } catch (err) {
        if (!cancelled) {
          const message = err instanceof Error ? err.message : 'Failed to fetch events'
          console.error('[useAgentEvents] poll error:', message)
          setError(message)
        }
      }
    }

    // Poll immediately on mount, then on interval
    poll()
    const intervalId = setInterval(poll, POLL_INTERVAL_MS)

    return () => {
      cancelled = true
      clearInterval(intervalId)
    }
  }, [taskId])

  return { events, error }
}
