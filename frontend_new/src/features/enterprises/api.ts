import { apiGet, apiSend, type Paginated } from '../../shared/api/client'
import { demoUser, mockMode } from '../../shared/api/mode'
import { departmentKey, employee, matches, paginate, type RawEnterprise, type RawUser } from '../../shared/api/adapters'
import type { Employee, EmployeesQuery, Enterprise, NewEmployee } from './types'
export const fetchEnterprises = async ():Promise<Enterprise[]> => {
  if(mockMode) return apiGet('/enterprises')
  const rows=await apiGet<RawEnterprise[]>('/enterprises')
  return Promise.all(rows.map(async e=>{const names=demoUser()?.role==='РП' ? [...new Set((await apiGet<RawUser[]>(`/enterprises/${e.id}/users`)).map(u=>u.department).filter((d): d is string=>!!d))] : await apiGet<string[]>(`/enterprises/${e.id}/departments`); return {id:String(e.id),name:e.name,departments:names.map(name=>({id:departmentKey(e.id,name),name}))}}))
}
export const fetchEmployees = async(q:EmployeesQuery):Promise<Paginated<Employee>> => {
  if(mockMode) return apiGet('/employees',{...q})
  const ents=await apiGet<RawEnterprise[]>('/enterprises')
  const rows=(await Promise.all(ents.filter(e=>!q.enterpriseId||String(e.id)===q.enterpriseId).map(e=>apiGet<RawUser[]>(`/enterprises/${e.id}/users`)))).flat()
  return paginate(rows.map(employee).filter(e=>matches(q.search,e.fullName,e.email,e.role,e.departmentName)&&(!q.departmentId||e.departmentId===q.departmentId)),q.page,q.pageSize)
}
export const fetchEmployeeRoles = () => mockMode ? apiGet<string[]>('/employee-roles') : Promise.resolve(['РП','Начальник отдела','Сотрудник','Методолог'])
export const addEmployee = async(payload:NewEmployee):Promise<Employee> => {
  if(mockMode) return apiSend('POST','/employees',payload)
  const [enterprise_id,department]=payload.enterpriseId ? [Number(payload.enterpriseId),payload.department??''] : JSON.parse(payload.departmentId) as [number,string]
  return employee(await apiSend<RawUser>('POST','/users',{full_name:payload.fullName,email:payload.email,role:payload.role,department,enterprise_id,password:payload.password}))
}
