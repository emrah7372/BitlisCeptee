import { useState } from 'react'
import { Outlet } from 'react-router-dom'
import Sidebar from './Sidebar'
import Topbar from './Topbar'
import ConfirmDialog from '@/components/ui/ConfirmDialog'

export default function AdminLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false)

  return (
    <div className="flex h-screen overflow-hidden bg-surface">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <div className="flex flex-1 flex-col overflow-hidden">
        <Topbar onMenuClick={() => setSidebarOpen(true)} />

        <main className="flex-1 overflow-y-auto bg-surface px-4 py-6 sm:px-8">
          <Outlet />
        </main>
      </div>

      {/* Global confirm dialog — available to all pages via useConfirmStore */}
      <ConfirmDialog />
    </div>
  )
}
