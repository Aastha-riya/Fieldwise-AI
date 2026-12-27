import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Plus, X, Activity } from 'lucide-react'
import Layout from '../components/layout/Layout'
import TaskCard from '../components/tasks/TaskCard'
import LoadingSpinner from '../components/common/LoadingSpinner'
import ErrorMessage from '../components/common/ErrorMessage'
import { tasksApi } from '../api/tasks'
import { eventsApi } from '../api/events'
import { extractApiError } from '../api/client'
import { useTaskStore } from '../store/taskStore'
import type { Task, AgentEvent } from '../types'

function formatRelative(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime()
  const mins = Math.floor(diff / 60_000)
  if (mins < 1) return 'Just now'
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24) return `${hrs}h ago`
  return `${Math.floor(hrs / 24)}d ago`
}

interface NewTaskModalProps {
  onClose: () => void
  onCreated: (task: Task) => void
}

function NewTaskModal({ onClose, onCreated }: NewTaskModalProps) {
  const [title, setTitle] = useState('')
  const [workerId, setWorkerId] = useState('')
  const [taskPackId, setTaskPackId] = useState('inbound_inspection')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!title.trim() || !workerId.trim()) return
    setSubmitting(true)
    setError(null)
    try {
      const task = await tasksApi.create({ title: title.trim(), worker_id: workerId.trim(), task_pack_id: taskPackId })
      onCreated(task)
    } catch (err: unknown) {
      setError(extractApiError(err, 'Failed to create task'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="w-full max-w-md rounded-xl border border-slate-border bg-navy-800 shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-border px-6 py-4">
          <h2 className="text-base font-semibold text-white">New Task</h2>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-700 hover:text-white transition-colors"
            aria-label="Close modal"
          >
            <X size={18} />
          </button>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="space-y-4 p-6">
          {error && <ErrorMessage message={error} />}

          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-slate-300" htmlFor="task-title">
              Task Title <span className="text-red-400">*</span>
            </label>
            <input
              id="task-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Inbound pallet inspection — Bay 3"
              required
              className="w-full rounded-lg border border-slate-border bg-navy-900 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-accent-blue focus:outline-none focus:ring-1 focus:ring-accent-blue"
            />
          </div>

          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-slate-300" htmlFor="worker-id">
              Worker ID <span className="text-red-400">*</span>
            </label>
            <input
              id="worker-id"
              type="text"
              value={workerId}
              onChange={(e) => setWorkerId(e.target.value)}
              placeholder="e.g. W-001"
              required
              className="w-full rounded-lg border border-slate-border bg-navy-900 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-accent-blue focus:outline-none focus:ring-1 focus:ring-accent-blue"
            />
          </div>

          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-slate-300" htmlFor="task-pack-id">
              Task Pack
            </label>
            <select
              id="task-pack-id"
              value={taskPackId}
              onChange={(e) => setTaskPackId(e.target.value)}
              className="w-full rounded-lg border border-slate-border bg-navy-900 px-3 py-2 text-sm text-white focus:border-accent-blue focus:outline-none focus:ring-1 focus:ring-accent-blue"
            >
              <option value="inbound_inspection">Inbound Inspection</option>
            </select>
          </div>

          <div className="flex gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="flex-1 rounded-lg border border-slate-border bg-transparent px-4 py-2 text-sm font-medium text-slate-300 hover:bg-slate-700 hover:text-white transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting || !title.trim() || !workerId.trim()}
              className="flex-1 rounded-lg bg-accent-blue px-4 py-2 text-sm font-medium text-white hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              {submitting ? 'Creating…' : 'Create Task'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

export default function Dashboard() {
  const navigate = useNavigate()
  const { tasks, setTasks, setCurrentTask, events, appendEvents } = useTaskStore()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [showModal, setShowModal] = useState(false)
  const [recentEvents, setRecentEvents] = useState<AgentEvent[]>([])

  useEffect(() => {
    async function load() {
      setLoading(true)
      setError(null)
      try {
        const taskList = await tasksApi.list()
        setTasks(taskList)

        // Fetch events for the first 3 tasks to populate recent activity
        const eventFetches = taskList.slice(0, 3).map((t) =>
          eventsApi.poll(t.id).catch(() => [] as AgentEvent[])
        )
        const eventArrays = await Promise.all(eventFetches)
        const allEvents = eventArrays.flat()
        appendEvents(allEvents)

        // Combine with any already-known events and take latest 5
        const combined = [...events, ...allEvents]
        const unique = Array.from(new Map(combined.map((e) => [e.id, e])).values())
        const sorted = unique.sort((a, b) => b.id - a.id).slice(0, 5)
        setRecentEvents(sorted)
      } catch (err: unknown) {
        setError(extractApiError(err, 'Failed to load tasks'))
      } finally {
        setLoading(false)
      }
    }
    load()
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  function handleTaskClick(task: Task) {
    setCurrentTask(task)
    navigate(`/tasks/${task.id}`)
  }

  function handleTaskCreated(task: Task) {
    setTasks([task, ...tasks])
    setShowModal(false)
  }

  return (
    <Layout pageTitle="Dashboard">
      {/* Page header */}
      <div className="mb-6 flex items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-white">Task Overview</h1>
          <p className="mt-0.5 text-sm text-slate-400">
            {tasks.length} task{tasks.length !== 1 ? 's' : ''} in the system
          </p>
        </div>
        <button
          onClick={() => setShowModal(true)}
          className="flex items-center gap-2 rounded-lg bg-accent-blue px-4 py-2 text-sm font-medium text-white hover:bg-blue-600 transition-colors"
        >
          <Plus size={16} />
          New Task
        </button>
      </div>

      {loading && (
        <div className="flex justify-center py-16">
          <LoadingSpinner label="Loading tasks…" />
        </div>
      )}

      {!loading && error && <ErrorMessage message={error} className="mb-6" />}

      {!loading && !error && (
        <div className="grid gap-6 lg:grid-cols-3">
          {/* Task grid — 2 cols md, 2 cols lg within the main area */}
          <div className="lg:col-span-2 space-y-4">
            <h2 className="text-sm font-semibold uppercase tracking-widest text-slate-400">
              All Tasks
            </h2>
            {tasks.length === 0 ? (
              <div className="flex flex-col items-center justify-center rounded-xl border border-slate-border bg-navy-800 py-16 text-slate-500">
                <p className="text-sm">No tasks yet.</p>
                <p className="mt-1 text-xs">Click "+ New Task" to create your first task.</p>
              </div>
            ) : (
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {tasks.map((task) => (
                  <TaskCard
                    key={task.id}
                    task={task}
                    onClick={() => handleTaskClick(task)}
                  />
                ))}
              </div>
            )}
          </div>

          {/* Recent activity feed */}
          <div className="space-y-4">
            <h2 className="text-sm font-semibold uppercase tracking-widest text-slate-400">
              Recent Activity
            </h2>
            <div className="rounded-xl border border-slate-border bg-navy-800 divide-y divide-slate-border">
              {recentEvents.length === 0 ? (
                <div className="flex flex-col items-center justify-center gap-2 py-10 text-slate-500">
                  <Activity size={24} />
                  <p className="text-sm">No recent activity</p>
                </div>
              ) : (
                recentEvents.map((event) => (
                  <div key={event.id} className="px-4 py-3 space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="rounded-full bg-slate-700 px-2 py-0.5 text-xs font-medium text-slate-300 truncate max-w-[140px]">
                        {event.event_type}
                      </span>
                      <span className="shrink-0 text-xs text-slate-500">
                        {formatRelative(event.created_at)}
                      </span>
                    </div>
                    <p className="text-sm text-slate-300 line-clamp-2">{event.description}</p>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {showModal && (
        <NewTaskModal
          onClose={() => setShowModal(false)}
          onCreated={handleTaskCreated}
        />
      )}
    </Layout>
  )
}
