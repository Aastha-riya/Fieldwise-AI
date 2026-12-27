import { useState, useEffect, useCallback } from 'react'
import { tasksApi } from '../api/tasks'
import type { TaskDetail } from '../types'

export function useTaskState(taskId: number): {
  task: TaskDetail | null
  loading: boolean
  error: string | null
  refresh: () => void
} {
  const [task, setTask] = useState<TaskDetail | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)
  const [tick, setTick] = useState(0)

  const refresh = useCallback(() => {
    setTick(t => t + 1)
  }, [])

  useEffect(() => {
    let cancelled = false

    const fetchTask = async () => {
      setLoading(true)
      setError(null)
      try {
        const data = await tasksApi.get(taskId)
        if (!cancelled) {
          setTask(data)
        }
      } catch (err) {
        if (!cancelled) {
          const message = err instanceof Error ? err.message : 'Failed to fetch task'
          setError(message)
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    fetchTask()

    return () => {
      cancelled = true
    }
  }, [taskId, tick])

  return { task, loading, error, refresh }
}
