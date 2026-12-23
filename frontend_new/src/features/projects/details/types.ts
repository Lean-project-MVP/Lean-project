export type PlanTaskStatus = 'in_progress' | 'not_started' | 'unassigned' | 'done' | 'review' | 'rp_review' | 'rework'

export interface PlanTask {
  id: string
  order: number
  blockName?: string
  startDate?: string
  assigneeId?: number | null
  files?: {id:number;name:string;size:number}[]
  title: string
  role: string | null
  assignee: string | null
  dueDate: string // 'YYYY-MM-DD'
  status: PlanTaskStatus
}

export interface ProjectDetails {
  id: string
  name: string
  factoryName: string
  enterpriseId?: number
  status?: string
  department: string
  tasks: PlanTask[]
}