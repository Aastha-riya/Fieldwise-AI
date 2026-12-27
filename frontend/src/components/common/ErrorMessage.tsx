import { AlertCircle } from 'lucide-react'

interface ErrorMessageProps {
  message: string
  title?: string
  className?: string
}

/**
 * Stateless error display component. Preserves form data because it only
 * renders feedback — it does not reset or touch any form state.
 */
export default function ErrorMessage({
  message,
  title = 'Something went wrong',
  className = '',
}: ErrorMessageProps) {
  return (
    <div
      role="alert"
      className={`flex gap-3 rounded-lg border border-red-500/30 bg-red-500/10 p-4 ${className}`}
    >
      <AlertCircle size={18} className="shrink-0 mt-0.5 text-red-400" />
      <div>
        <p className="text-sm font-medium text-red-300">{title}</p>
        <p className="mt-0.5 text-sm text-red-200/80">{message}</p>
      </div>
    </div>
  )
}
