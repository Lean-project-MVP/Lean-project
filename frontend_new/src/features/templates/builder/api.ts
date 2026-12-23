import { apiGet, apiSend } from '../../../shared/api/client'
import { mockMode } from '../../../shared/api/mode'
import { template, type RawTemplate } from '../../../shared/api/adapters'
import type { SaveTemplatePayload, TemplateDetails } from './types'
interface RawTemplateTask {id:number;name:string;description:string|null;target_department:string;duration_days:number;block_name?:string}
export const fetchTemplateDetails = async (id:string): Promise<TemplateDetails> => {
  if(mockMode) return apiGet(`/templates/${id}`)
  const [t,tasks] = await Promise.all([apiGet<RawTemplate>(`/templates/${id}`),apiGet<RawTemplateTask[]>(`/templates/${id}/tasks`)])
  return {...template(t),tasks:tasks.map(t=>({id:String(t.id),title:t.name,description:t.description??'',role:t.target_department,dueDays:t.duration_days,blockName:t.block_name}))}
}
export const fetchRoles = () => mockMode ? apiGet<string[]>('/roles') : apiGet<string[]>('/templates/departments')
export const saveTemplate = async (id:string,payload:SaveTemplatePayload): Promise<TemplateDetails> => {
  if(mockMode) return apiSend('PUT',`/templates/${id}`,payload)
  await apiSend('PUT',`/templates/${id}`,{tasks:payload.tasks.map(t=>({name:t.title,description:t.description,target_department:t.role,duration_days:t.dueDays??1,block_name:t.blockName??'Основной блок'})),blocks:payload.blocks,status:payload.status==='published'?'Опубликован':payload.status==='review'?'На проверке':payload.status==='draft'?'Черновик':undefined})
  return fetchTemplateDetails(id)
}
