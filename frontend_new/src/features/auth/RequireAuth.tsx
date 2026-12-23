import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { allowed, demoUser, homePath, mockMode } from '../../shared/api/mode'
import { getToken } from './authStorage'

export function RequireAuth() {
  const location = useLocation()
  if (mockMode ? getToken() !== 'mock-token' : !demoUser()) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  if (!allowed(location.pathname)) return <Navigate to={homePath()} replace />
  return <Outlet />
}