import { apiGet, type Paginated } from '../../shared/api/client'
import { mockMode } from '../../shared/api/mode'
import { template, matches, paginate, type RawTemplate } from '../../shared/api/adapters'
import type { Template, TemplateCategory, TemplatesQuery } from './types'
export const fetchTemplates = async (q: TemplatesQuery): Promise<Paginated<Template>> => mockMode ? apiGet('/templates',{...q}) : paginate((await apiGet<RawTemplate[]>('/templates')).map(template).filter(t=>matches(q.search,t.name,t.description)&&(!q.status||t.status===q.status)),q.page,q.pageSize)
export const fetchTemplateCategories = (): Promise<TemplateCategory[]> => mockMode ? apiGet('/template-categories') : Promise.resolve([])
