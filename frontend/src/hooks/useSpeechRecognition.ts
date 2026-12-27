import { useState, useEffect, useRef, useCallback } from 'react'

export interface SpeechRecognitionHookOptions {
  onFinalTranscript?: (transcript: string) => void
}

const TIMEOUT_MS = 10000


export function useSpeechRecognition(options?: SpeechRecognitionHookOptions): {
  isSupported: boolean
  isListening: boolean
  interimTranscript: string
  finalTranscript: string
  error: string | null
  start: (lang?: string) => void
  stop: () => void
  resetTranscript: () => void
} {
  const [isSupported, setIsSupported] = useState(false)
  const [isListening, setIsListening] = useState(false)
  const [interimTranscript, setInterimTranscript] = useState('')
  const [finalTranscript, setFinalTranscript] = useState('')
  const [error, setError] = useState<string | null>(null)

  const recognitionRef = useRef<SpeechRecognition | null>(null)
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    const SpeechRecognitionAPI =
      typeof window !== 'undefined'
        ? window.SpeechRecognition || window.webkitSpeechRecognition
        : undefined
    setIsSupported(!!SpeechRecognitionAPI)
  }, [])

  const clearTimeout_ = useCallback(() => {
    if (timeoutRef.current !== null) {
      clearTimeout(timeoutRef.current)
      timeoutRef.current = null
    }
  }, [])

  const start = useCallback(
    (lang: string = 'en-US') => {
      const SpeechRecognitionAPI =
        typeof window !== 'undefined'
          ? window.SpeechRecognition || window.webkitSpeechRecognition
          : undefined

      if (!SpeechRecognitionAPI) {
        setError('Speech recognition is not supported in this browser')
        return
      }

      // Abort any active session before starting a new one
      if (recognitionRef.current) {
        recognitionRef.current.abort()
      }

      const recognition = new SpeechRecognitionAPI()
      recognition.lang = lang
      recognition.continuous = false
      recognition.interimResults = true

      recognition.onresult = (event: SpeechRecognitionEvent) => {
        let interim = ''
        let final = ''

        for (let i = event.resultIndex; i < event.results.length; i++) {
          const result = event.results[i]
          if (result.isFinal) {
            final += result[0].transcript
          } else {
            interim += result[0].transcript
          }
        }

        if (interim) {
          setInterimTranscript(interim)
        }

        if (final) {
          setFinalTranscript(final)
          setInterimTranscript('')
          options?.onFinalTranscript?.(final)
        }
      }

      recognition.onerror = (event: SpeechRecognitionErrorEvent) => {
        setError(event.message || event.error || 'Speech recognition error')
        setIsListening(false)
        clearTimeout_()
      }

      recognition.onend = () => {
        clearTimeout_()
        setIsListening(false)
      }

      recognitionRef.current = recognition

      // 10-second timeout: abort if onend hasn't fired
      timeoutRef.current = setTimeout(() => {
        recognitionRef.current?.abort()
        setError('Speech recognition timed out')
      }, TIMEOUT_MS)

      recognition.start()
      setIsListening(true)
      setError(null)
    },
    [options, clearTimeout_]
  )

  const stop = useCallback(() => {
    clearTimeout_()
    recognitionRef.current?.abort()
    setIsListening(false)
  }, [clearTimeout_])

  const resetTranscript = useCallback(() => {
    setInterimTranscript('')
    setFinalTranscript('')
  }, [])

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      clearTimeout_()
      if (recognitionRef.current) {
        recognitionRef.current.abort()
      }
    }
  }, [clearTimeout_])

  return {
    isSupported,
    isListening,
    interimTranscript,
    finalTranscript,
    error,
    start,
    stop,
    resetTranscript,
  }
}
