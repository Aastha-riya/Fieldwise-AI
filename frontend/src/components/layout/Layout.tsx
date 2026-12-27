import { type ReactNode } from 'react'
import Sidebar from './Sidebar'
import TopBar from './TopBar'

interface LayoutProps {
  children: ReactNode
  pageTitle?: string
}

export default function Layout({ children, pageTitle }: LayoutProps) {
  return (
    <div className="flex h-screen bg-navy-900 text-white overflow-hidden">
      <Sidebar />

      <div className="flex flex-1 flex-col min-w-0">
        <TopBar title={pageTitle} />

        <main className="flex-1 overflow-y-auto p-6">
          {children}
        </main>
      </div>
    </div>
  )
}
