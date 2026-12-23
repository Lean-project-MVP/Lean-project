import { mockMode } from './mode'

export class ApiError extends Error {
  readonly status: number
  readonly detail: string
  constructor(status: number, detail: string) {
    const hints: Record<number, string> = {
      0: 'Не удалось связаться с сервером. Проверьте запуск бэкенда.',
      401: 'Не удалось подтвердить пользователя. Войдите снова.',
      403: 'У вашей роли нет доступа к этому действию.',
      404: 'Запрошенные данные или эндпоинт не найдены.',
      422: 'Сервер отклонил введённые данные.',
      500: 'Внутренняя ошибка бэкенда. Сообщите разработчику.',
      502: 'Бэкенд недоступен. Проверьте запуск сервера.',
      503: 'Сервис временно недоступен.',
    }
    super(`${hints[status] ?? `Ошибка запроса (${status}).`}${detail ? ` ${detail}` : ''}`)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}
const BASE_URL = import.meta.env.VITE_API_URL ?? '/api'
type Params = Record<string, string | number | undefined>
function headers(): Record<string,string> {
  const token=localStorage.getItem('lean_v02_token')
  return !mockMode && token ? {Authorization:`Bearer ${token}`} : {}
}
async function request<T>(url: string | URL, init: RequestInit): Promise<T> {
  let response: Response
  try { response = await fetch(url, { ...init, signal: init.signal ?? AbortSignal.timeout(15000) }) }
  catch (e) { if (e instanceof Error && e.name === 'TimeoutError') throw new ApiError(0, 'Время ожидания истекло.'); if (e instanceof Error && e.name === 'AbortError') throw e; throw new ApiError(0, '') }
  if (!response.ok) {
    if (!mockMode && response.status===401 && !String(url).includes('/auth/login')) {
      localStorage.removeItem('lean_v02_token'); localStorage.removeItem('lean_v02_user');
      if (window.location.pathname!=='/login') window.location.replace('/login');
    }
    const data = await response.json().catch(() => null)
    const detail = data?.detail
    throw new ApiError(response.status, typeof detail === 'string' ? detail : Array.isArray(detail) ? detail.map((x: {loc?: string[]; msg?: string}) => `${x.loc?.join('.') ?? ''}: ${x.msg ?? ''}`).join('; ') : '')
  }
  if (response.status === 204) return undefined as T
  return response.json()
}
export function apiGet<T>(path: string, params?: Params): Promise<T> {
  const url = new URL(BASE_URL + path, window.location.origin)
  Object.entries(params ?? {}).forEach(([key, value]) => {
    if (value !== undefined && value !== '') url.searchParams.set(key, String(value))
  })
  return request<T>(url, { headers: headers() })
}
export function apiSend<T>(method: 'POST' | 'PUT' | 'DELETE' | 'PATCH', path: string, body?: unknown): Promise<T> {
  return request<T>(BASE_URL + path, { method, headers: { 'Content-Type': 'application/json', ...headers() }, body: body === undefined ? undefined : JSON.stringify(body) })
}
export interface Paginated<T> { items: T[]; total: number }

export const apiUpload = <T>(path:string,body:FormData)=>request<T>(BASE_URL+path,{method:'POST',headers:headers(),body})
export async function apiDownload(path:string,name:string){const r=await fetch(BASE_URL+path,{headers:headers()});if(!r.ok)throw new ApiError(r.status,'');const url=URL.createObjectURL(await r.blob());const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
