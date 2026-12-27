import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  ClipboardList,
  FolderOpen,
  Bot,
  CheckCircle,
  FileText,
} from 'lucide-react'

const NAV_ITEMS = [
  { to: '/',                label: 'Dashboard',         Icon: LayoutDashboard },
  { to: '/tasks',           label: 'Task Workspace',    Icon: ClipboardList },
  { to: '/evidence',        label: 'Evidence Centre',   Icon: FolderOpen },
  { to: '/copilot',         label: 'AI Copilot',        Icon: Bot },
  { to: '/validation',      label: 'Validation Centre', Icon: CheckCircle },
  { to: '/report',          label: 'Report Centre',     Icon: FileText },
]

export default function Sidebar() {
  return (
    <aside className="flex h-screen w-56 flex-col bg-navy-900 border-r border-slate-border shrink-0">
      {/* Brand */}
      <div className="flex items-center gap-2 px-5 py-5 border-b border-slate-border">
        <span className="text-accent-teal font-bold text-sm tracking-widest uppercase">
          FIELDWISE
        </span>
        <span className="text-white font-bold text-sm tracking-widest uppercase">AI</span>
      </div>

      {/* Nav */}
      <nav className="flex-1 overflow-y-auto py-4">
        <ul className="space-y-1 px-2">
          {NAV_ITEMS.map(({ to, label, Icon }) => (
            <li key={to}>
              <NavLink
                to={to}
                end={to === '/'}
                className={({ isActive }) =>
                  [
                    'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
                    isActive
                      ? 'bg-accent-blue/10 text-accent-blue-light'
                      : 'text-slate-400 hover:bg-slate-800 hover:text-white',
                  ].join(' ')
                }
              >
                <Icon size={18} className="shrink-0" />
                <span>{label}</span>
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      {/* Footer */}
      <div className="px-5 py-4 border-t border-slate-border">
        <p className="text-xs text-slate-500">v0.1.0</p>
      </div>
    </aside>
  )
}
