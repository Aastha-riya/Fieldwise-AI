import { ImageOff } from 'lucide-react'
import { useState } from 'react'
import QualityBadge from './QualityBadge'
import ConfidenceBadge from '../common/ConfidenceBadge'

interface ImageThumbnailProps {
  /** URL or path to the image */
  src: string
  alt?: string
  qualityStatus?: 'ACCEPTABLE' | 'BLURRED' | string
  confidence?: number
  className?: string
}

export default function ImageThumbnail({
  src,
  alt = 'Evidence image',
  qualityStatus,
  confidence,
  className = '',
}: ImageThumbnailProps) {
  const [error, setError] = useState(false)

  return (
    <div className={`relative overflow-hidden rounded-lg bg-navy-800 ${className}`}>
      {error ? (
        <div className="flex h-full w-full items-center justify-center min-h-[80px] text-slate-500">
          <ImageOff size={24} />
        </div>
      ) : (
        <img
          src={src}
          alt={alt}
          className="h-full w-full object-cover"
          onError={() => setError(true)}
        />
      )}

      {/* Quality overlay — top-right corner */}
      {qualityStatus && (
        <div className="absolute top-1.5 right-1.5">
          <QualityBadge quality={qualityStatus} />
        </div>
      )}

      {/* Confidence overlay — bottom-left corner */}
      {confidence !== undefined && (
        <div className="absolute bottom-1.5 left-1.5">
          <ConfidenceBadge confidence={confidence} />
        </div>
      )}
    </div>
  )
}
