import { deadlineLabel } from '../../../shared/ui/deadline'
import { apiDownload } from '../../../shared/api/client'
import { Link, useParams } from 'react-router-dom'
import { Table, Tabs, Button, Select, Space, message } from 'antd'
import { useQuery, useQueryClient, useMutation } from '@tanstack/react-query'
import { mockMode, demoUser } from '../../../shared/api/mode'
import { fetchExecutors, assignExecutor, changeProject, reviewTask } from './api'
import type { TableColumnsType } from 'antd'
import dayjs from 'dayjs'
import { StatusBadge } from '../../../shared/ui/StatusBadge'
import { useProjectDetails } from './hooks'
import type { PlanTask, PlanTaskStatus } from './types'
import styles from './ProjectDetailsPage.module.css'

const STATUS_META: Record<
  PlanTaskStatus,
  { label: string; tone: 'green' | 'yellow' | 'gray' | 'red' }
> = {
  in_progress: { label: 'В работе', tone: 'green' },
  review: { label: 'На проверке у начальника', tone: 'yellow' },
  rp_review: { label: 'На проверке у РП', tone: 'yellow' },
  rework: { label: 'На доработке', tone: 'yellow' },
  done: { label: 'Выполнено', tone: 'green' },
  not_started: { label: 'Не начато', tone: 'gray' },
  unassigned: { label: 'Не назначен', tone: 'red' },
}

const columns: TableColumnsType<PlanTask> = [
  { title: '№', dataIndex: 'order', width: 60 },
  { title: 'Блок', dataIndex: 'blockName', render: (v:string|undefined)=>v??'—' },
  { title: 'Задача', dataIndex: 'title' },
  { title: 'Отдел', dataIndex: 'role', render: (v: string | null) => v ?? '—' },
  { title: 'Исполнитель', dataIndex: 'assignee', render: (v: string | null) => v ?? '—' },
  {
    title: 'Плановый срок',
    dataIndex: 'dueDate',
    render: (d: string,t) => deadlineLabel(d,t.status==='done'),
  },
  {
    title: 'Статус',
    dataIndex: 'status',
    render: (s: PlanTaskStatus) => (
      <StatusBadge label={STATUS_META[s].label} tone={STATUS_META[s].tone} />
    ),
  },
]

function tasksLabel(n: number) {
  const mod10 = n % 10
  const mod100 = n % 100
  if (mod10 === 1 && mod100 !== 11) return `${n} задача требует`
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return `${n} задачи требуют`
  return `${n} задач требуют`
}

export function ProjectDetailsPage() {
  const { id = '' } = useParams()
  const { data, isLoading, isError } = useProjectDetails(id)

  const qc = useQueryClient()
  const canWrite = !mockMode && demoUser()?.role === 'РП'
  const users = useQuery({queryKey:['executors',data?.enterpriseId],queryFn:()=>fetchExecutors(data!.enterpriseId!),enabled:canWrite && !!data?.enterpriseId})
  const action = useMutation({mutationFn:(fn:()=>Promise<unknown>)=>fn(),onSuccess:()=>{message.success('Сохранено');void qc.invalidateQueries({queryKey:['project',id]});void qc.invalidateQueries({queryKey:['projects']})},onError:(e)=>message.error(e.message)})
  if (isLoading) return <p>Загрузка...</p>
  if (isError || !data) return <p>Не удалось загрузить проект.</p>

  const unassigned = data.tasks.filter((t) => t.status === 'unassigned').length

  const displayColumns: TableColumnsType<PlanTask> = columns.map(c => c.title === 'Исполнитель' && canWrite ? {...c,render:(_,t)=> data.status === 'Черновик' ? <Select style={{minWidth:160}} value={t.assigneeId??undefined} placeholder="Назначить" disabled={action.isPending} options={users.data?.filter(u=>u.role==='Начальник отдела').map(u=>({value:u.id,label:`${u.full_name} (${u.department??'—'})`}))} onChange={v=>action.mutate(()=>assignExecutor(t.id,v))}/> : t.assignee??'—'} : c)
  if(!mockMode && canWrite) displayColumns.push({title:'Файлы',render:(_,t)=>t.files?.map(f=><Button key={f.id} type="link" onClick={()=>void apiDownload(`/tasks/${t.id}/files/${f.id}`,f.name).catch(e=>message.error(e.message))}>{f.name}</Button>)})
  if(canWrite) displayColumns.push({title:'Действия',render:(_,t)=>t.status==='rp_review' ? <Space><Button disabled={action.isPending} onClick={()=>action.mutate(()=>reviewTask(t.id,'Выполнено'))}>Принять</Button><Button disabled={action.isPending} onClick={()=>action.mutate(()=>reviewTask(t.id,'В работе'))}>Вернуть</Button></Space>:null})
  const dates=data.tasks.flatMap(t=>[t.startDate,t.dueDate]).filter((d):d is string=>!!d).sort()
  const first=dayjs(dates[0]); const span=Math.max(1,dayjs(dates[dates.length-1]).diff(first,'day')+1)
  return (
    <div>
      <Link to="/projects" className={styles.back}>
        ← Назад
      </Link>

      <h1 className={styles.title}>{data.name}</h1>
      <p className={styles.meta}>
        <span>Завод {data.factoryName}</span>
        {data.status==="Черновик"&&<span>При запуске задачи будут распределены между сотрудниками отделов.</span>}
      </p>

      {canWrite && <Space style={{marginBottom:16}}>{data.status==='Черновик' && <Button type="primary" disabled={unassigned>0||!data.tasks.length||action.isPending} onClick={()=>action.mutate(()=>changeProject(id,'start'))}>Запустить проект</Button>}{data.status==='В работе' && <Button type="primary" disabled={!data.tasks.length||data.tasks.some(t=>t.status!=='done')||action.isPending} onClick={()=>action.mutate(()=>changeProject(id,'complete'))}>Завершить проект</Button>}</Space>}
      <Tabs
        items={[
          {
            key: 'plan',
            label: 'План задач',
            children: (
              <>
                <Table<PlanTask>
                  rowKey="id"
                  columns={displayColumns}
                  dataSource={data.tasks}
                  rowClassName={t=>t.status==='unassigned'?styles.unassignedRow:''}
                  pagination={{ pageSize: 4, hideOnSinglePage: true, align: 'end' }}
                />
                {unassigned > 0 && (
                  <div className={styles.banner}>
                    {tasksLabel(unassigned)} назначения исполнителя
                  </div>
                )}
              </>
            ),
          },
          ...(!mockMode ? [{key:'gantt',label:'Диаграмма Ганта',children:<div><p>Серый — план; зелёный — утверждено РП; красный — просрочено или не назначено.</p>{dates.length>0&&<p>{first.format('DD.MM.YYYY')} — {dayjs(dates[dates.length-1]).format('DD.MM.YYYY')}</p>}{data.tasks.map(t=><div key={t.id} style={{display:'flex',gap:12,alignItems:'center',marginBottom:12}}><span style={{width:220}}><small style={{display:"block",color:"#666"}}>{t.blockName}</small>{t.title}</span><div style={{flex:1,background:'#eee',height:24,position:'relative'}}>{t.startDate&&t.dueDate&&<div title={`${t.startDate} — ${t.dueDate}`} style={{position:'absolute',height:24,left:`${100*dayjs(t.startDate).diff(first,'day')/span}%`,width:`${100*(dayjs(t.dueDate).diff(dayjs(t.startDate),'day')+1)/span}%`,background:t.status==='unassigned'||(t.status!=='done'&&dayjs(t.dueDate).isBefore(dayjs(),'day'))?'#c73c3c':t.status==='done'?'#467f65':'#9ca3af'}}/>}</div></div>)}</div>}] : []),
          { key: 'info' , label: 'Информация', children: <p>Раздел в разработке</p> },
          { key: 'effect', label: 'Эффект', children: <p>Раздел в разработке</p> },
        ]}
      />
    </div>
  )
}