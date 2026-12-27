import { useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'

interface LoadingSpinnerProps {
  /** Delay in ms before the spinner appears. Defaults to 500 ms. */
  delay?: number
  size?: number
  className?: string
  label?: string
}

/**
 * Shows a spinner only after `delay` ms (default 500 ms) have elapsed.
 * This prevents a flash of the spinner on fast loads.
 */
export default function LoadingSpinner({
  delay = 500,
  size = 24,
  className = '',
  label = 'Loading…',
}: LoadingSpinnerProps) {
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    const timer = setTimeout(() => setVisible(true), delay)
    return () => clearTimeout(timer)
  }, [delay])

  if (!visible) return null

  return (
    <div className={`flex items-center justify-center gap-2 text-slate-400 ${className}`} role="status" aria-label={label}>
      <Loader2 size={size} className="animate-spin text-accent-blue" />
      <span className="text-sm">{label}</span>
    </div>
  )
}
