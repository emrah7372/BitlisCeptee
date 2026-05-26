import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import AdminLayout from '@/components/layout/AdminLayout'
import RequireAuth from '@/components/auth/RequireAuth'
import LoginPage from '@/pages/Login'
import DashboardPage from '@/pages/Dashboard'
import LinesPage from '@/pages/Lines'
import LineRoutePage from '@/pages/LineRoute'
import StopsPage from '@/pages/Stops'
import SchedulesPage from '@/pages/Schedules'
import VehiclesPage from '@/pages/Vehicles'
import DevicesPage from '@/pages/Devices'
import LiveTrackingPage from '@/pages/LiveTracking'
import AnnouncementsPage from '@/pages/Announcements'
import PushNotificationsPage from '@/pages/PushNotifications'
import NotificationsPage from '@/pages/Notifications'
import UsersPage from '@/pages/Users'
import SettingsPage from '@/pages/Settings'
import SmtpSettingsPage from '@/pages/SmtpSettings'
import DriverModePage from '@/pages/DriverMode'

export default function App() {
  return (
    <BrowserRouter basename="/admin">
      <Routes>
        {/* Public */}
        <Route path="/login" element={<LoginPage />} />

        {/* Protected admin area */}
        <Route
          path="/"
          element={
            <RequireAuth>
              <AdminLayout />
            </RequireAuth>
          }
        >
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="dashboard"              element={<DashboardPage />} />
          <Route path="lines"                  element={<LinesPage />} />
          <Route path="lines/:lineId/route"    element={<LineRoutePage />} />
          <Route path="stops"                  element={<StopsPage />} />
          <Route path="schedules"              element={<SchedulesPage />} />
          <Route path="vehicles"               element={<VehiclesPage />} />
          <Route path="devices"                element={<DevicesPage />} />
          <Route path="live-tracking"          element={<LiveTrackingPage />} />
          <Route path="driver-mode"            element={<DriverModePage />} />
          <Route path="announcements"          element={<AnnouncementsPage />} />
          <Route path="push-notifications"    element={<PushNotificationsPage />} />
          <Route path="notifications"          element={<NotificationsPage />} />
          <Route path="users"                  element={<UsersPage />} />
          <Route path="settings"               element={<SettingsPage />} />
          <Route path="settings/smtp"          element={<SmtpSettingsPage />} />
        </Route>

        {/* 404 fallback */}
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
