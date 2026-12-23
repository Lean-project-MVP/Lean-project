import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { ConfigProvider } from 'antd'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ApiError } from './shared/api/client'
import App from './app/App'
import { appTheme } from './app/theme'
import './index.css'
import '@fontsource/hind-siliguri/400.css'
import '@fontsource/hind-siliguri/500.css'

const queryClient = new QueryClient({ defaultOptions: { queries: {
  staleTime: 30_000,
  refetchOnWindowFocus: false,
  retry: (count, error) => error instanceof ApiError && error.status !== 0 ? false : count < 1,
} } })

async function enableMocking() {
  if (import.meta.env.VITE_USE_MOCKS !== 'true') {
    if ('serviceWorker' in navigator) {
      const registrations = await navigator.serviceWorker.getRegistrations()
      const isMock = (url?: string) => !!url && new URL(url).pathname.endsWith('/mockServiceWorker.js')
      const controlled = isMock(navigator.serviceWorker.controller?.scriptURL)
      await Promise.all(registrations.filter(r => [r.active, r.waiting, r.installing].some(w => isMock(w?.scriptURL))).map(r => r.unregister()))
      if (controlled && !sessionStorage.getItem('lean-msw-reload')) {
        sessionStorage.setItem('lean-msw-reload', '1')
        window.location.reload()
        return false
      }
      if (controlled) throw new Error('Отключите mockServiceWorker в DevTools и обновите страницу.')
      sessionStorage.removeItem('lean-msw-reload')
    }
    return true
  }
  sessionStorage.removeItem('lean-msw-reload')
  const { worker } = await import('./mocks/browser')
  await worker.start()
  return true
}

enableMocking().then((ready) => {
  if (!ready) return
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <ConfigProvider theme={appTheme}>
          <BrowserRouter>
            <App />
          </BrowserRouter>
        </ConfigProvider>
      </QueryClientProvider>
    </StrictMode>,
  )
}).catch((error: unknown) => {
  const root = document.getElementById('root')
  if (root) root.textContent = `Не удалось запустить приложение: ${String(error)}`
})
