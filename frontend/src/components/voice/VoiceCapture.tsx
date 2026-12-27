import { useState, useEffect, useCallback } from 'react'
import {
  Mic,
  MicOff,
  RefreshCw,
  PenLine,
  AlertTriangle,
  X,
  Globe,
} from 'lucide-react'
import { useSpeechRecognition } from '../../hooks/useSpeechRecognition'

// ─── Types ────────────────────────────────────────────────────────────────

export interface VoiceCaptureProps {
  /** Called when a final transcript is produced. */
  onFinalTranscript: (transcript: string) => void
  /** Called when the user opts to switch to text input (from fallback or error notification). */
  onSwitchToText?: () => void
  className?: string
}

type NotificationType = 'timeout_error' | 'engine_error'

interface Notification {
  type: NotificationType
  message: string
}

// ─── Hindi availability detection ─────────────────────────────────────────

/**
 * Returns true if the browser's Web Speech API reports hi-IN as a supported
 * language. Because the browser API has no synchronous enumeration method we
 * conservatively probe by attempting a recogniser with lang=hi-IN. If the
 * browser is Chromium-based it generally supports hi-IN; on Firefox (which
 * lacks SpeechRecognition) isSupported will already be false.
 *
 * We use a simple capability flag stored in module scope so the check only
 * runs once.
 */
function detectHindiSupport(): boolean {
  if (typeof window === 'undefined') return false
  const SpeechAPI = window.SpeechRecognition || window.webkitSpeechRecognition
  // If the API itself is absent, Hindi is definitely unavailable.
  if (!SpeechAPI) return false
  // Chromium-based browsers that support the API generally support hi-IN.
  // We use the user-agent as a heuristic because there is no programmatic
  // "list supported languages" method in the Web Speech API.
  const ua = navigator.userAgent.toLowerCase()
  const isChromium = ua.includes('chrome') || ua.includes('chromium') || ua.includes('edg/')
  return isChromium
}

// ─── Supported languages config ───────────────────────────────────────────

interface Language {
  code: string
  label: string
}

const LANG_EN: Language = { code: 'en-US', label: 'English (US)' }
const LANG_HI: Language = { code: 'hi-IN', label: 'हिंदी (Hindi)' }

// ─── Component ────────────────────────────────────────────────────────────

export default function VoiceCapture({
  onFinalTranscript,
  onSwitchToText,
  className = '',
}: VoiceCaptureProps) {
  const [selectedLang, setSelectedLang] = useState<Language>(LANG_EN)
  const [notification, setNotification] = useState<Notification | null>(null)
  const [hindiAvailable] = useState<boolean>(() => detectHindiSupport())
  const [manualText, setManualText] = useState('')

  const handleFinalTranscript = useCallback(
    (transcript: string) => {
      setNotification(null)
      onFinalTranscript(transcript)
    },
    [onFinalTranscript]
  )

  const { isSupported, isListening, interimTranscript, finalTranscript, error, start, stop, resetTranscript } =
    useSpeechRecognition({ onFinalTranscript: handleFinalTranscript })

  // Surface hook errors as notifications
  useEffect(() => {
    if (!error) return
    const isTimeout = error.toLowerCase().includes('timed out')
    setNotification({
      type: isTimeout ? 'timeout_error' : 'engine_error',
      message: isTimeout
        ? 'No speech detected within 10 seconds.'
        : `Speech recognition error: ${error}`,
    })
  }, [error])

  // ── Handlers ──────────────────────────────────────────────────────────

  const handleToggle = useCallback(() => {
    if (isListening) {
      stop()
    } else {
      setNotification(null)
      resetTranscript()
      start(selectedLang.code)
    }
  }, [isListening, start, stop, resetTranscript, selectedLang])

  const handleLanguageChange = useCallback(
    (lang: Language) => {
      if (lang.code === selectedLang.code) return
      setSelectedLang(lang)
      if (isListening) {
        // Restart recognition with the new language
        stop()
        setNotification(null)
        resetTranscript()
        // Slight delay to let the previous session terminate
        setTimeout(() => start(lang.code), 100)
      }
    },
    [selectedLang, isListening, stop, start, resetTranscript]
  )

  const handleRetry = useCallback(() => {
    setNotification(null)
    resetTranscript()
    start(selectedLang.code)
  }, [start, resetTranscript, selectedLang])

  const handleSwitchToText = useCallback(() => {
    setNotification(null)
    stop()
    onSwitchToText?.()
  }, [stop, onSwitchToText])

  const handleManualSubmit = useCallback(() => {
    if (manualText.trim()) {
      onFinalTranscript(manualText.trim())
      setManualText('')
    }
  }, [manualText, onFinalTranscript])

  // ── Render: Text fallback when Web Speech API is absent ───────────────

  if (!isSupported) {
    return (
      <div
        className={`rounded-xl border border-slate-border bg-navy-800 p-5 ${className}`}
        aria-label="Voice input unavailable – text fallback"
      >
        {/* Unavailability notice */}
        <div className="mb-4 flex items-start gap-3 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3">
          <AlertTriangle size={16} className="mt-0.5 shrink-0 text-amber-400" />
          <div>
            <p className="text-sm font-medium text-amber-300">Voice input unavailable</p>
            <p className="mt-0.5 text-xs text-amber-200/70">
              Your browser does not support the Web Speech API. Use text input below.
            </p>
          </div>
        </div>

        {/* Text input */}
        <label className="block text-xs font-medium text-slate-400 mb-1" htmlFor="voice-fallback-text">
          Type your observation
        </label>
        <textarea
          id="voice-fallback-text"
          rows={3}
          value={manualText}
          onChange={(e) => setManualText(e.target.value)}
          placeholder="Describe your observation here…"
          className="w-full resize-none rounded-lg border border-slate-border bg-navy-900 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-accent-blue focus:outline-none focus:ring-1 focus:ring-accent-blue"
        />
        <button
          onClick={handleManualSubmit}
          disabled={!manualText.trim()}
          className="mt-3 flex items-center gap-2 rounded-lg bg-accent-blue px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-accent-blue-light disabled:cursor-not-allowed disabled:opacity-40"
        >
          <PenLine size={15} />
          Submit text
        </button>
      </div>
    )
  }

  // ── Render: Normal voice capture UI ───────────────────────────────────

  const displayTranscript = isListening ? interimTranscript : finalTranscript

  return (
    <div
      className={`rounded-xl border border-slate-border bg-navy-800 p-5 ${className}`}
      aria-label="Voice capture"
    >
      {/* ── Language selector ─────────────────────────────────────────── */}
      <div className="mb-4 flex items-center gap-2">
        <Globe size={14} className="shrink-0 text-slate-400" />
        <span className="text-xs font-medium text-slate-400 mr-1">Language:</span>

        <button
          onClick={() => handleLanguageChange(LANG_EN)}
          aria-pressed={selectedLang.code === LANG_EN.code}
          className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
            selectedLang.code === LANG_EN.code
              ? 'bg-accent-blue text-white'
              : 'bg-navy-700 text-slate-300 hover:bg-navy-700/70'
          }`}
        >
          {LANG_EN.label}
        </button>

        {hindiAvailable && (
          <button
            onClick={() => handleLanguageChange(LANG_HI)}
            aria-pressed={selectedLang.code === LANG_HI.code}
            className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
              selectedLang.code === LANG_HI.code
                ? 'bg-accent-teal text-white'
                : 'bg-navy-700 text-slate-300 hover:bg-navy-700/70'
            }`}
          >
            {LANG_HI.label}
          </button>
        )}
      </div>

      {/* ── Microphone button ─────────────────────────────────────────── */}
      <div className="flex flex-col items-center gap-4 py-2">
        <button
          onClick={handleToggle}
          aria-label={isListening ? 'Stop recording' : 'Start recording'}
          className={`relative flex h-16 w-16 items-center justify-center rounded-full transition-all focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-navy-800 ${
            isListening
              ? 'bg-red-500 text-white hover:bg-red-600 focus:ring-red-400'
              : 'bg-accent-blue text-white hover:bg-accent-blue-light focus:ring-accent-blue'
          }`}
        >
          {/* Pulsing ring while listening */}
          {isListening && (
            <span
              className="absolute inline-flex h-full w-full animate-ping rounded-full bg-red-400 opacity-30"
              aria-hidden="true"
            />
          )}
          {isListening ? <MicOff size={24} /> : <Mic size={24} />}
        </button>

        <p className="text-xs text-slate-400">
          {isListening ? 'Listening… tap to stop' : 'Tap to start speaking'}
        </p>
      </div>

      {/* ── Live transcript display ───────────────────────────────────── */}
      <div
        aria-live="polite"
        aria-atomic="false"
        className={`mt-4 min-h-[72px] rounded-lg border px-4 py-3 text-sm transition-colors ${
          isListening
            ? 'border-accent-blue/40 bg-navy-900'
            : 'border-slate-border bg-navy-900'
        }`}
      >
        {displayTranscript ? (
          <span className={isListening ? 'text-slate-300 italic' : 'text-white'}>
            {displayTranscript}
          </span>
        ) : (
          <span className="text-slate-500 select-none">
            {isListening ? 'Waiting for speech…' : 'Transcript will appear here'}
          </span>
        )}
      </div>

      {/* ── Error / timeout notification ──────────────────────────────── */}
      {notification && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3"
        >
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-start gap-2">
              <AlertTriangle size={15} className="mt-0.5 shrink-0 text-amber-400" />
              <div>
                <p className="text-sm font-medium text-amber-300">
                  {notification.type === 'timeout_error' ? 'No speech detected' : 'Recognition error'}
                </p>
                <p className="mt-0.5 text-xs text-amber-200/70">{notification.message}</p>
              </div>
            </div>
            <button
              onClick={() => setNotification(null)}
              aria-label="Dismiss notification"
              className="shrink-0 text-slate-400 hover:text-white"
            >
              <X size={14} />
            </button>
          </div>

          {/* Action buttons */}
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              onClick={handleRetry}
              className="flex items-center gap-1.5 rounded-md bg-amber-500/20 px-3 py-1.5 text-xs font-medium text-amber-200 hover:bg-amber-500/30 transition-colors"
            >
              <RefreshCw size={12} />
              Retry speech input
            </button>
            {onSwitchToText && (
              <button
                onClick={handleSwitchToText}
                className="flex items-center gap-1.5 rounded-md bg-slate-700 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-600 transition-colors"
              >
                <PenLine size={12} />
                Switch to text input
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
