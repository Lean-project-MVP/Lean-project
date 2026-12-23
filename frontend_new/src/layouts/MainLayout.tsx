import { useQuery } from '@tanstack/react-query'
import { apiGet } from '../shared/api/client'
import { Badge, Button, Popover } from 'antd'
import { allowed, demoUser, mockMode } from '../shared/api/mode'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { clearToken } from '../features/auth/authStorage'
import styles from './MainLayout.module.css'

const menu = [
  { to: '/enterprises', label: 'Предприятия' },
  { to: '/templates', label: 'Шаблоны' },
  { to: '/projects', label: 'Проекты' },
  { to: '/tasks', label: 'Задачи' },
  { to: '/profile', label: 'Профиль' },
]

export function MainLayout() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const notifications=useQuery({queryKey:['notifications'],queryFn:()=>apiGet<{id:string;text:string;path:string}[]>('/notifications'),enabled:!mockMode,refetchInterval:30000})
  const logout = () => {
    clearToken()
    queryClient.clear() // чтобы следующий пользователь не увидел чужие данные
    navigate('/login', { replace: true })
  }

  return (
    <div className={styles.root}>
      <aside className={styles.sidebar}>
        <div className={styles.logo}>Lean Project</div>
        <nav className={styles.nav}>
          {menu.filter(item => allowed(item.to)).map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                isActive ? `${styles.link} ${styles.active}` : styles.link
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <button type="button" className={styles.logout} onClick={logout}>
          Выйти
        </button>
      </aside>
      <main className={styles.content}>
        {!mockMode && <p style={{color: "#666"}}>Роль: {demoUser()?.role}</p>}
        {!mockMode&&<div style={{display:"flex",justifyContent:"flex-end"}}><Popover trigger="click" title="Уведомления" content={<div>{notifications.data?.length?notifications.data.map(n=><div key={n.id}><Button type="link" onClick={()=>navigate(n.path)}>{n.text}</Button></div>):"Нет новых уведомлений"}</div>}><Badge count={notifications.data?.length??0}><Button>🔔</Button></Badge></Popover></div>}
        <Outlet />
      </main>
    </div>
  )
}