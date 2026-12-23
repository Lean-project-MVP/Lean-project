import { apiGet, apiSend, type Paginated } from '../../shared/api/client'
import { demoUser, mockMode } from '../../shared/api/mode'
import { task, paginate, matches, deadlineMatches, type RawTask, type RawUser } from '../../shared/api/adapters'
import type { Assignee, Task, TasksQuery } from './types'
export const fetchTasks = async(q:TasksQuery):Promise<Paginated<Task>> => mockMode ? apiGet('/tasks',{...q}) : paginate((await apiGet<RawTask[]>(q.scope==='department'?'/tasks/department':'/tasks')).map(task).filter(t=>matches(q.search,t.title,t.description,t.projectName)&&(!q.status||t.status===q.status)&&(!q.assigneeId||t.assignee?.id===q.assigneeId)&&deadlineMatches(t.dueDate,q.deadline)),q.page,q.pageSize)
export const fetchAssignees = async():Promise<Assignee[]> => {if(mockMode)return apiGet('/task-assignees'); const id=demoUser()?.enterpriseId; if(!id)return []; return (await apiGet<RawUser[]>(`/enterprises/${id}/users`)).filter(u=>u.role==='Сотрудник'||u.id===demoUser()?.id).map(u=>({id:String(u.id),name:u.full_name}))}
export const assignTask = async(payload:{id:string;assigneeId:string}):Promise<Task> => mockMode ? apiSend('PUT',`/tasks/${payload.id}/assign`,{assigneeId:payload.assigneeId}) : task(await apiSend<RawTask>('PATCH',`/tasks/${payload.id}/assign`,{assigned_user_id:Number(payload.assigneeId)}))
