interface QualityBadgeProps {
  quality: 'ACCEPTABLE' | 'BLURRED' | string
  className?: string
}

const QUALITY_STYLES: Record<string, string> = {
  ACCEPTABLE: 'bg-green-500/20 text-green-300',
  BLURRED:    'bg-red-500/20 text-red-300',
}

export default function QualityBadge({ quality, className = '' }: QualityBadgeProps) {
  const style = QUALITY_STYLES[quality] ?? 'bg-slate-600 text-slate-300'

  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${style} ${className}`}
    >
      {quality}
    </span>
  )
}
