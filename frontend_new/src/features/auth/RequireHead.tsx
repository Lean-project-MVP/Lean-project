import { demoUser, mockMode } from "../../shared/api/mode"
import { Navigate, Outlet } from 'react-router-dom'
import { useProfile } from '../profile/hooks'

export function RequireHead() {
  const { data: profile, isLoading } = useProfile()

  if (!mockMode) return demoUser()?.role === 'Начальник отдела' ? <Outlet /> : <Navigate to="/tasks/my" replace />
  if (isLoading) return null
  if (profile?.role !== 'head') return <Navigate to="/tasks/my" replace />
  return <Outlet />
}