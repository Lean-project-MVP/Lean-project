import { apiSend,apiUpload } from '../../shared/api/client'
import { useQueryClient } from '@tanstack/react-query'
import { Modal,Form,Select,Space,Upload } from 'antd'
import { useMemo, useState } from 'react'
import { demoUser, mockMode } from '../../shared/api/mode'
import { Alert, Button, Input, Table, Tabs, Tree, message } from 'antd'
import type { DataNode } from 'antd/es/tree'
import type { TableColumnsType } from 'antd'
import { useDebouncedValue } from '../../shared/hooks/useDebouncedValue'
import { AddEmployeeModal } from './AddEmployeeModal'
import { useAddEmployee, useEmployeeRoles, useEmployees, useEnterprises } from './hooks'
import type { Employee, NewEmployee } from './types'
import styles from './EnterprisesPage.module.css'

const PAGE_SIZE = 10

const columns: TableColumnsType<Employee> = [
  { title: 'ФИО', dataIndex: 'fullName' },
  { title: 'Отдел', dataIndex: 'departmentName' },
  { title: 'Роль', dataIndex: 'role' },
  {
    title: 'Email',
    dataIndex: 'email',
    render: (email: string) => <a href={`mailto:${email}`}>{email}</a>,
  },
]

export function EnterprisesPage() {
  const qc=useQueryClient()
  const [adminAction,setAdminAction]=useState<'enterprise'|'import'|'edit'|null>(null)
  const [editUser,setEditUser]=useState<Employee>()
  const [adminForm]=Form.useForm<{name?:string;region?:string;enterpriseId?:string;fullName?:string;email?:string;role?:string;department?:string;password?:string}>()
  const [excel,setExcel]=useState<File>()
  const [busy,setBusy]=useState(false)
  const [treeSearch, setTreeSearch] = useState('')
  const [selectedKey, setSelectedKey] = useState<string>()
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [modalOpen, setModalOpen] = useState(false)

  const debouncedSearch = useDebouncedValue(search)

  const { data: enterprises } = useEnterprises()
  const { data: roles } = useEmployeeRoles()
  const addEmployee = useAddEmployee()

  // ключи дерева: "e:<id завода>" и "d:<id цеха>"
  const enterpriseId = selectedKey?.startsWith('e:') ? selectedKey.slice(2) : undefined
  const departmentId = selectedKey?.startsWith('d:') ? selectedKey.slice(2) : undefined

  const { data, isFetching, isError, error, refetch } = useEmployees({
    search: debouncedSearch || undefined,
    enterpriseId,
    departmentId,
    page,
    pageSize: PAGE_SIZE,
  })

  const treeData = useMemo<DataNode[]>(() => {
    const q = treeSearch.trim().toLowerCase()
    return (enterprises ?? [])
      .map((e) => {
        const enterpriseMatches = e.name.toLowerCase().includes(q)
        const departments = e.departments.filter(
          (d) => enterpriseMatches || d.name.toLowerCase().includes(q),
        )
        return { e, departments, visible: enterpriseMatches || departments.length > 0 }
      })
      .filter((x) => !q || x.visible)
      .map(({ e, departments }) => ({
        key: `e:${e.id}`,
        title: e.name,
        children: departments.map((d) => ({ key: `d:${d.id}`, title: d.name })),
      }))
  }, [enterprises, treeSearch])

  const handleAdd = (values: NewEmployee) => {
    addEmployee.mutate(values, {
      onSuccess: () => {
        message.success('Сотрудник добавлен')
        setModalOpen(false)
        setPage(1)
      },
      onError: (e) => message.error(e.message),
    })
  }

  const isAdmin=!mockMode&&demoUser()?.role==='Администратор'
  const openAction=(action:'enterprise'|'import'|'edit',emp?:Employee)=>{adminForm.resetFields();setExcel(undefined);setEditUser(emp);if(emp)adminForm.setFieldsValue({enterpriseId:emp.enterpriseId,fullName:emp.fullName,email:emp.email,role:emp.role,department:emp.departmentName==='—'?'':emp.departmentName});setAdminAction(action)}
  const saveAdmin=async()=>{try{const v=await adminForm.validateFields();setBusy(true);if(adminAction==='enterprise')await apiSend('POST','/enterprises',{name:v.name,region:v.region});else if(adminAction==='import'){if(!excel)throw new Error('Выберите Excel-файл');const body=new FormData();body.append('file',excel);body.append('password',v.password??'');const r=await apiUpload<{created:number}>(`/enterprises/${v.enterpriseId}/import`,body);message.success(`Добавлено: ${r.created}`)}else if(editUser)await apiSend('PUT',`/users/${editUser.id}`,{enterprise_id:Number(v.enterpriseId),full_name:v.fullName,email:v.email,role:v.role,department:v.department,password:v.password||undefined});await qc.invalidateQueries({queryKey:['enterprises']});await qc.invalidateQueries({queryKey:['employees']});setAdminAction(null);message.success('Сохранено')}catch(e){if(e instanceof Error)message.error(e.message)}finally{setBusy(false)}}
  return (
    <div>
      <div className={styles.header}>
        <div>
          <h1 className={styles.title}>Предприятия и роли</h1>
          <p className={styles.subtitle}>Управление структурой заводов и назначение ролей</p>
        </div>
        <Space>{isAdmin&&<><Button onClick={()=>openAction('enterprise')}>+ Добавить завод</Button><Button onClick={()=>openAction('import')}>Загрузить Excel</Button></>}<Button disabled={!mockMode && demoUser()?.role !== 'Администратор'} type="primary" size="large" onClick={() => setModalOpen(true)}>
          + Добавить сотрудника
        </Button></Space>
      </div>

      <div className={styles.columns}>
        <aside className={styles.panel}>
          <h2 className={styles.panelTitle}>Предприятия</h2>
          <Input
            placeholder="Поиск по предприятию..."
            value={treeSearch}
            onChange={(e) => setTreeSearch(e.target.value)}
            allowClear
          />
          <div className={styles.tree}>
            {treeData.length === 0 ? (
              <p>Ничего не найдено</p>
            ) : (
              <Tree
                key={treeSearch}
                defaultExpandAll
                treeData={treeData}
                selectedKeys={selectedKey ? [selectedKey] : []}
                onSelect={(keys) => {
                  setSelectedKey(keys[0] as string | undefined) // повторный клик снимает фильтр
                  setPage(1)
                }}
              />
            )}
          </div>
        </aside>

        <section className={styles.panel}>
          <Tabs
            
            items={[
              {
                key: 'employees',
                label: 'Сотрудники',
                children: (
                  <>
                    <Input
                      className={styles.search}
                      placeholder="Поиск по сотрудникам..."
                      value={search}
                      onChange={(e) => {
                        setSearch(e.target.value)
                        setPage(1)
                      }}
                      allowClear
                    />
                    {isError && <Alert showIcon type="error" message={error?.message ?? "Не удалось загрузить данные"} action={<Button size="small" onClick={() => void refetch()}>Повторить</Button>} />}
                    <Table<Employee>
                      rowKey="id"
                      columns={isAdmin?[...columns,{title:"Действие",render:(_,emp)=><Space><Button onClick={()=>openAction("edit",emp)}>Редактировать</Button><Button danger onClick={()=>Modal.confirm({title:"Удалить учётную запись?",content:"Вход будет заблокирован, история сохранится.",onOk:async()=>{try{await apiSend("DELETE",`/users/${emp.id}`);await qc.invalidateQueries({queryKey:["employees"]});await qc.invalidateQueries({queryKey:["enterprises"]});message.success("Учётная запись удалена")}catch(e){message.error((e as Error).message);throw e}}})}>Удалить</Button></Space>}]:columns}
                      dataSource={data?.items}
                      loading={isFetching}
                      locale={{ emptyText: 'Сотрудники не найдены' }}
                      pagination={{
                        current: page,
                        pageSize: PAGE_SIZE,
                        total: data?.total ?? 0,
                        onChange: setPage,
                        showSizeChanger: false,
                        align: 'center',
                      }}
                    />
                  </>
                ),
              },
              {
                key: 'roles',
                label: 'Роли',
                children: (
                  <Table<{ name: string }>
                    rowKey="name"
                    columns={[{ title: 'Роль', dataIndex: 'name' }]}
                    dataSource={roles?.map((name) => ({ name }))}
                    pagination={false}
                  />
                ),
              },
            ]}
          />
        </section>
      </div>

      <Modal open={!!adminAction} title={adminAction==='enterprise'?'Добавить завод':adminAction==='import'?'Импорт сотрудников':'Редактировать сотрудника'} onCancel={()=>setAdminAction(null)} onOk={()=>void saveAdmin()} confirmLoading={busy} forceRender>
        <Form form={adminForm} layout="vertical" preserve={false}>{adminAction==='enterprise'?<><Form.Item name="name" label="Название" rules={[{required:true}]}><Input/></Form.Item><Form.Item name="region" label="Регион"><Input/></Form.Item></>:<><Form.Item name="enterpriseId" label="Завод" rules={[{required:true}]}><Select options={enterprises?.map(e=>({value:e.id,label:e.name}))}/></Form.Item>{adminAction==='edit'?<><Form.Item name="fullName" label="ФИО" rules={[{required:true}]}><Input/></Form.Item><Form.Item name="email" label="Email" rules={[{required:true,type:'email'}]}><Input/></Form.Item><Form.Item name="role" label="Роль" rules={[{required:true}]}><Select options={roles?.map(r=>({value:r,label:r}))}/></Form.Item><Form.Item name="department" label="Отдел" dependencies={["role"]} rules={[({getFieldValue})=>({validator:(_,v)=>["Начальник отдела","Сотрудник"].includes(getFieldValue("role"))&&!v?.trim()?Promise.reject(new Error("Укажите отдел")):Promise.resolve()})]}><Input/></Form.Item></>:<><p>Колонки Excel: ФИО, Email, Роль, Отдел. Формат .xlsx.</p><Upload accept=".xlsx" maxCount={1} beforeUpload={file=>{setExcel(file);return false}} onRemove={()=>setExcel(undefined)}><Button>Выбрать файл</Button></Upload></>}<Form.Item name="password" label={adminAction==='import'?'Начальный пароль для новых аккаунтов':'Новый пароль (необязательно)'} rules={[{required:adminAction==='import',min:10}]}><Input.Password/></Form.Item></>}</Form>
      </Modal>
      <AddEmployeeModal
        open={modalOpen}
        loading={addEmployee.isPending}
        onCancel={() => setModalOpen(false)}
        onSubmit={handleAdd}
      />
    </div>
  )
}