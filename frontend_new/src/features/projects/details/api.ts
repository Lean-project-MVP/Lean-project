import { mockMode } from '../../../shared/api/mode'
import { apiGet, apiSend } from '../../../shared/api/client'
import { task, type RawTask, type RawProject, type RawUser } from '../../../shared/api/adapters'
import type { ProjectDetails } from './types'
export const fetchProjectDetails = async (id: string): Promise<ProjectDetails> => {
  if(mockMode) return apiGet(`/projects/${id}`)
  const p = await apiGet<RawProject & {enterprise_id:number;tasks:(RawTask & {target_department:string;plan_start:string})[]}>(`/projects/${id}`)
  return {id:String(p.id),name:p.name,factoryName:p.enterprise_name??'—',department:'—',status:p.status,enterpriseId:p.enterprise_id,tasks:p.tasks.map((t,i)=>({id:String(t.id),order:i+1,blockName:t.block_name,title:t.name,role:t.target_department,assignee:t.assigned_user_name,assigneeId:t.assigned_user_id,files:t.files,startDate:t.plan_start,dueDate:t.plan_end??'',status:task(t).status}))}
}
export const fetchExecutors = (id:number) => apiGet<RawUser[]>(`/enterprises/${id}/users`)
export const assignExecutor = (id:string,user:number) => apiSend('PATCH',`/tasks/${id}/assign`,{assigned_user_id:user})
export const changeProject = (id:string,action:string) => apiSend('PATCH',`/projects/${id}/${action}`)
export const reviewTask = (id:string,status:string) => apiSend('PATCH',`/tasks/${id}/status`,{status})
