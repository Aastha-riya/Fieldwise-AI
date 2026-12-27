interface ConfidenceBadgeProps {
  /** Confidence score from 0.0 to 1.0 */
  confidence: number
  className?: string
}

function confidenceStyle(score: number): string {
  if (score >= 0.80) return 'bg-green-500/15 text-green-300'
  if (score >= 0.60) return 'bg-amber-500/15 text-amber-300'
  return 'bg-red-500/15 text-red-300'
}

function confidenceLabel(score: number): string {
  if (score >= 0.80) return 'High'
  if (score >= 0.60) return 'Medium'
  return 'Low'
}

export default function ConfidenceBadge({ confidence, className = '' }: ConfidenceBadgeProps) {
  const pct = Math.round(confidence * 100)
  const style = confidenceStyle(confidence)
  const label = confidenceLabel(confidence)

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ${style} ${className}`}
      title={`Confidence: ${pct}%`}
    >
      <span>{label}</span>
      <span className="opacity-70">({pct}%)</span>
    </span>
  )
}
