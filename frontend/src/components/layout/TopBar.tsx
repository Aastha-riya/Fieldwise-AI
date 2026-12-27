import { Bell, Settings } from 'lucide-react'

interface TopBarProps {
  title?: string
}

export default function TopBar({ title }: TopBarProps) {
  return (
    <header className="flex h-14 items-center justify-between border-b border-slate-border bg-navy-800 px-6 shrink-0">
      {/* Page title */}
      <h1 className="text-sm font-semibold text-white tracking-wide">
        {title ?? 'FIELDWISE AI'}
      </h1>

      {/* Actions */}
      <div className="flex items-center gap-3">
        <button
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-700 hover:text-white transition-colors"
          aria-label="Notifications"
        >
          <Bell size={18} />
        </button>
        <button
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-700 hover:text-white transition-colors"
          aria-label="Settings"
        >
          <Settings size={18} />
        </button>

        {/* Avatar placeholder */}
        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-accent-teal/20 text-accent-teal text-xs font-semibold uppercase select-none">
          W
        </div>
      </div>
    </header>
  )
}
