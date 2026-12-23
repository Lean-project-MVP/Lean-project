import { apiGet, apiSend, type Paginated } from '../../shared/api/client'
import { mockMode } from '../../shared/api/mode'
import { project, paginate, matches, type RawEnterprise, type RawProject } from '../../shared/api/adapters'
import type { Factory, Project, ProjectsQuery } from './types'
export const fetchFactories = async (): Promise<Factory[]> => mockMode ? apiGet('/factories') : (await apiGet<RawEnterprise[]>('/enterprises')).map(e => ({id:String(e.id),name:e.name}))
export const fetchProjects = async (q: ProjectsQuery): Promise<Paginated<Project>> => {
  if (mockMode) return apiGet('/projects',{...q})
  const [rows, enterprises] = await Promise.all([apiGet<RawProject[]>('/projects'),apiGet<RawEnterprise[]>('/enterprises')])
  return paginate(rows.map(p=>project(p,enterprises)).filter(p=>matches(q.search,p.name,p.description) && (!q.status || p.status===q.status) && (!q.factoryId || p.factory.id===q.factoryId) && (!q.dateFrom || p.planStart && p.planStart>=q.dateFrom) && (!q.dateTo || p.planEnd && p.planEnd<=q.dateTo)),q.page,q.pageSize)
}
export const createProject = async (payload: {templateId:string}): Promise<Project> => {
  if (mockMode) return apiSend('POST','/projects',payload)
  const t = await apiGet<{name:string}>(`/templates/${payload.templateId}`)
  const enterprises = await apiGet<RawEnterprise[]>('/enterprises')
  return project(await apiSend<RawProject>('POST','/projects',{template_id:Number(payload.templateId),name:t.name}),enterprises)
}
