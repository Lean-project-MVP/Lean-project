import { apiGet, apiSend, apiUpload, type Paginated } from '../../../shared/api/client'
import { mockMode } from '../../../shared/api/mode'
import { myTask, paginate, matches, deadlineMatches, type RawTask } from '../../../shared/api/adapters'
import type { MyTask, MyTasksQuery } from './types'
export const fetchMyTasks = async(q:MyTasksQuery):Promise<Paginated<MyTask>> => mockMode ? apiGet('/my-tasks',{...q}) : paginate((await apiGet<RawTask[]>('/tasks')).map(myTask).filter(t=>(q.tab==='history'?t.status==='done':t.status!=='done')&&matches(q.search,t.title,t.projectName,t.description)&&(!q.status||t.status===q.status)&&deadlineMatches(t.dueDate,q.deadline)),q.page,q.pageSize)
export const completeMyTask = async(payload:{id:string;reportFileName?:string;file?:File}):Promise<MyTask> => {
  if(mockMode)return apiSend('PUT',`/my-tasks/${payload.id}/complete`,{reportFileName:payload.reportFileName})
  if(payload.file){const form=new FormData();form.append('file',payload.file);await apiUpload(`/tasks/${payload.id}/files`,form)}
  const t=await apiGet<RawTask>(`/tasks/${payload.id}`)
  const status=t.status==='Не начато'?'В работе':['В работе','На доработке'].includes(t.status)?'На проверке у начальника отдела':null
  if(!status)throw new Error('Нет доступного перехода статуса')
  return myTask(await apiSend<RawTask>('PATCH',`/tasks/${payload.id}/status`,{status}))
}
