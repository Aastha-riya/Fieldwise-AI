import { useEffect, useRef, useState } from 'react'
import { Bot, AlertTriangle, Send, Zap } from 'lucide-react'
import Layout from '../components/layout/Layout'
import LoadingSpinner from '../components/common/LoadingSpinner'
import ErrorMessage from '../components/common/ErrorMessage'
import { tasksApi } from '../api/tasks'
import { extractApiError } from '../api/client'
import { useTaskStore } from '../store/taskStore'
import type { NextActionItem } from '../types'

interface ChatMessage {
  id: number
  role: 'agent' | 'user'
  text: string
  isOoa?: boolean // out-of-authority
}

function isOutOfAuthority(text: string): boolean {
  return /authority|escalate/i.test(text)
}

export default function AICopilot() {
  const { currentTask, setCurrentTask, events } = useTaskStore()
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [nextSteps, setNextSteps] = useState<NextActionItem[]>([])
  const [loadingNext, setLoadingNext] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  // Seed chat with existing agent events on mount
  useEffect(() => {
    if (events.length > 0) {
      const seeded: ChatMessage[] = events
        .slice()
        .sort((a, b) => a.id - b.id)
        .map((e) => ({
          id: e.id,
          role: 'agent' as const,
          text: e.description,
          isOoa: isOutOfAuthority(e.description),
        }))
      setMessages(seeded)
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // Auto-scroll to bottom when messages change
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function handleSend(e: React.FormEvent) {
    e.preventDefault()
    if (!currentTask || !input.trim()) return

    const userText = input.trim()
    const userMsg: ChatMessage = {
      id: Date.now(),
      role: 'user',
      text: userText,
    }
    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setSending(true)
    setError(null)

    try {
      const response = await tasksApi.nextAction(currentTask.id, userText)
      if (response.status && response.status !== currentTask.status) {
        setCurrentTask({ ...currentTask, status: response.status })
      }
      const agentMsg: ChatMessage = {
        id: Date.now() + 1,
        role: 'agent',
        text: response.message,
        isOoa: isOutOfAuthority(response.message),
      }
      setMessages((prev) => [...prev, agentMsg])
      setNextSteps(response.next_actions ?? [])
    } catch (err: unknown) {
      setError(extractApiError(err, 'Failed to get AI response'))
    } finally {
      setSending(false)
    }
  }

  async function fetchNextAction() {
    if (!currentTask) return
    setLoadingNext(true)
    setError(null)
    try {
      const response = await tasksApi.nextAction(currentTask.id)
      if (response.status && response.status !== currentTask.status) {
        setCurrentTask({ ...currentTask, status: response.status })
      }
      const agentMsg: ChatMessage = {
        id: Date.now(),
        role: 'agent',
        text: response.message,
        isOoa: isOutOfAuthority(response.message),
      }
      setMessages((prev) => [...prev, agentMsg])
      setNextSteps(response.next_actions ?? [])
    } catch (err: unknown) {
      setError(extractApiError(err, 'Failed to get next action'))
    } finally {
      setLoadingNext(false)
    }
  }

  const PRIORITY_STYLES: Record<number, string> = {
    1: 'bg-red-500/15 text-red-300',
    2: 'bg-amber-500/15 text-amber-300',
    3: 'bg-blue-500/15 text-blue-300',
    4: 'bg-slate-700 text-slate-300',
  }

  return (
    <Layout pageTitle="AI Copilot">
      {!currentTask ? (
        <div className="flex flex-col items-center justify-center gap-3 py-24 text-slate-500">
          <Bot size={36} />
          <p className="text-base font-medium">No task selected</p>
          <p className="text-sm">Select a task from the Dashboard to use the AI Copilot.</p>
        </div>
      ) : (
        <div className="flex h-[calc(100vh-10rem)] gap-4">
          {/* ── Chat panel ── */}
          <div className="flex flex-1 flex-col rounded-xl border border-slate-border bg-navy-800 overflow-hidden">
            {/* Chat header */}
            <div className="flex items-center justify-between gap-3 border-b border-slate-border px-5 py-3">
              <div className="flex items-center gap-2">
                <Bot size={18} className="text-accent-teal" />
                <span className="text-sm font-semibold text-white">Fieldwise AI</span>
              </div>
              <button
                onClick={fetchNextAction}
                disabled={loadingNext}
                className="flex items-center gap-1.5 rounded-lg bg-accent-teal/10 px-3 py-1.5 text-xs font-medium text-accent-teal hover:bg-accent-teal/20 disabled:opacity-50 transition-colors"
              >
                <Zap size={12} />
                {loadingNext ? 'Thinking…' : 'Get Next Action'}
              </button>
            </div>

            {/* Message list */}
            <div className="flex-1 overflow-y-auto space-y-4 p-4">
              {messages.length === 0 && !sending && (
                <div className="flex flex-col items-center justify-center gap-2 py-16 text-slate-500">
                  <Bot size={28} />
                  <p className="text-sm">Start a conversation or click "Get Next Action"</p>
                </div>
              )}

              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={[
                    'flex',
                    msg.role === 'user' ? 'justify-end' : 'justify-start',
                  ].join(' ')}
                >
                  <div
                    className={[
                      'max-w-[75%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed',
                      msg.role === 'user'
                        ? 'bg-accent-blue text-white rounded-br-sm'
                        : msg.isOoa
                        ? 'border border-amber-500/30 bg-amber-500/5 text-amber-400 rounded-bl-sm'
                        : 'bg-navy-900 text-slate-200 rounded-bl-sm',
                    ].join(' ')}
                  >
                    {msg.isOoa && msg.role === 'agent' && (
                      <div className="mb-1.5 flex items-center gap-1.5 text-amber-400">
                        <AlertTriangle size={13} />
                        <span className="text-xs font-semibold uppercase tracking-wide">
                          Out of Authority
                        </span>
                      </div>
                    )}
                    {msg.text}
                  </div>
                </div>
              ))}

              {sending && (
                <div className="flex justify-start">
                  <div className="rounded-2xl rounded-bl-sm bg-navy-900 px-4 py-2.5">
                    <LoadingSpinner delay={0} size={16} label="" />
                  </div>
                </div>
              )}

              {error && <ErrorMessage message={error} />}

              <div ref={bottomRef} />
            </div>

            {/* Input bar */}
            <form onSubmit={handleSend} className="flex gap-2 border-t border-slate-border p-3">
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask the AI Copilot…"
                disabled={sending}
                className="flex-1 rounded-lg border border-slate-border bg-navy-900 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-accent-blue focus:outline-none disabled:opacity-50"
              />
              <button
                type="submit"
                disabled={sending || !input.trim()}
                className="rounded-lg bg-accent-blue p-2 text-white hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                aria-label="Send"
              >
                <Send size={16} />
              </button>
            </form>
          </div>

          {/* ── Next-action panel ── */}
          <aside className="hidden lg:flex w-72 shrink-0 flex-col rounded-xl border border-slate-border bg-navy-800 overflow-hidden">
            <div className="border-b border-slate-border px-5 py-3">
              <h2 className="text-sm font-semibold text-white">Next Steps</h2>
            </div>
            <div className="flex-1 overflow-y-auto p-4 space-y-3">
              {nextSteps.length === 0 ? (
                <p className="text-sm text-slate-500">
                  Click "Get Next Action" to see recommended steps.
                </p>
              ) : (
                nextSteps.map((step, idx) => (
                  <div
                    key={idx}
                    className="rounded-lg border border-slate-border bg-navy-900 p-3 space-y-1.5"
                  >
                    <div className="flex items-center gap-2">
                      <span
                        className={[
                          'rounded-full px-2 py-0.5 text-xs font-semibold',
                          PRIORITY_STYLES[step.priority] ?? PRIORITY_STYLES[4],
                        ].join(' ')}
                      >
                        P{step.priority}
                      </span>
                      <span className="text-xs font-mono text-slate-400 truncate">
                        {step.item_key}
                      </span>
                    </div>
                    <p className="text-sm font-medium text-white">{step.action_type.replace(/_/g, ' ')}</p>
                    <p className="text-xs text-slate-400">{step.description}</p>
                  </div>
                ))
              )}
            </div>
          </aside>
        </div>
      )}
    </Layout>
  )
}
