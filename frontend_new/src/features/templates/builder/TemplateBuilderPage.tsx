import { demoUser, mockMode } from '../../../shared/api/mode'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AutoComplete, Button, Form, Input, InputNumber, Select, Space, message, Popconfirm } from 'antd'
import { useRoles, useSaveTemplate, useTemplateDetails } from './hooks'
import type { TemplateTask } from './types'
import type { TemplateStatus } from '../types'
import styles from './TemplateBuilderPage.module.css'

type FormValues = Omit<TemplateTask, 'id'>
const DEFAULT_BLOCK = 'Основной блок'
export function TemplateBuilderPage() {
  const { id = '' } = useParams()
  const { data, isLoading, isError } = useTemplateDetails(id)
  const { data: roles } = useRoles()
  const save = useSaveTemplate(id)
  const methodologist = demoUser()?.role === 'Методолог'
  const readOnly = !mockMode && !(methodologist && data?.status==='draft' || demoUser()?.role==='Эксперт РЦК' && data?.status!=='published')
  const [form] = Form.useForm<FormValues>()
  const [tasks, setTasks] = useState<TemplateTask[]>([])
  const [blocks, setBlocks] = useState<string[]>([DEFAULT_BLOCK])
  const [blockName, setBlockName] = useState('')
  const [editingBlock, setEditingBlock] = useState<string | null>(null)
  const [dirtyTask, setDirtyTask] = useState(false)
  const [selectedId, setSelectedId] = useState<string | null>(null)

  useEffect(() => {
    if(data) {
      setBlocks(data.blocks?.length ? data.blocks : [DEFAULT_BLOCK])
      setTasks(data.tasks.map(t=>({...t,blockName:t.blockName??DEFAULT_BLOCK})))
      form.resetFields()
      form.setFieldsValue({blockName:data.blocks?.[0]??DEFAULT_BLOCK,dueDays:1})
      setSelectedId(null)
      setDirtyTask(false)
    }
  }, [data, form])

  const resetForm = (block = blocks[0]) => {
    setSelectedId(null)
    setDirtyTask(false)
    form.resetFields()
    form.setFieldsValue({blockName:block,dueDays:1})
  }
  const selectTask = (task: TemplateTask) => {
    setSelectedId(task.id)
    setDirtyTask(false)
    form.resetFields()
    form.setFieldsValue(task)
  }
  const handleFinish = (values: FormValues) => {
    const v = {...values,title:values.title.trim(),role:values.role.trim(),blockName:values.blockName??blocks[0]}
    if (selectedId) setTasks(prev=>prev.map(t=>t.id===selectedId?{...t,...v}:t))
    else setTasks(prev=>[...prev,{id:crypto.randomUUID?.()??String(Date.now()),...v}])
    resetForm(v.blockName)
  }
  const saveBlock = () => {
    const name=blockName.trim()
    if(!name || blocks.some(b=>b!==editingBlock && b.toLocaleLowerCase()===name.toLocaleLowerCase())) {
      message.error('Введите уникальное название блока'); return
    }
    if(editingBlock) {
      setBlocks(old=>old.map(b=>b===editingBlock?name:b))
      setTasks(old=>old.map(t=>t.blockName===editingBlock?{...t,blockName:name}:t))
      if(form.getFieldValue('blockName')===editingBlock)form.setFieldValue('blockName',name)
    } else setBlocks(old=>[...old,name])
    setBlockName('');setEditingBlock(null)
  }
  const removeBlock=(block:string)=>{
    if(tasks.some(t=>t.blockName===block)||blocks.length===1)return
    setBlocks(old=>old.filter(b=>b!==block))
    if(form.getFieldValue('blockName')===block)resetForm(blocks.find(b=>b!==block))
  }
  const saveTemplate = (status?:TemplateStatus) => {
    if(dirtyTask) {message.warning('Сначала сохраните изменения задачи в правой панели');return}
    if(status && status!=='draft' && !tasks.length){message.error('Добавьте хотя бы одну задачу');return}
    if(tasks.some(t=>!t.title.trim()||!t.role.trim()||!Number.isInteger(t.dueDays)||Number(t.dueDays)<1||Number(t.dueDays)>3650)){
      message.error('Проверьте название, отдел и длительность: целое число от 1 до 3650 дней');return
    }
    save.mutate({tasks,blocks,status}, {
      onSuccess:()=>message.success(status==='published'?'Шаблон опубликован':status==='review'?'Методология передана эксперту':'Шаблон сохранён'),
      onError:e=>message.error(e.message)
    })
  }
  if(isLoading)return <p>Загрузка...</p>
  if(isError||!data)return <p>Не удалось загрузить шаблон.</p>
  return <div>
    <Link to="/templates" className={styles.back}>← Назад к шаблонам</Link>
    <div className={styles.header}>
      <div><h1 className={styles.title}>{data.name}</h1><p className={styles.subtitle}>{data.status==='published'?'Опубликован':data.status==='review'?'На проверке у эксперта':'Конструктор методологии'}</p></div>
      {!readOnly&&<div className={styles.actions}>
        <Button loading={save.isPending} onClick={()=>saveTemplate()}>Сохранить</Button>
        <Button type="primary" loading={save.isPending} onClick={()=>saveTemplate(methodologist?'review':'published')}>{methodologist?'Передать эксперту':'Опубликовать'}</Button>
      </div>}
    </div>
    <div className={styles.columns}>
      <section className={styles.panel}>
        <div className={styles.panelHeader}><h2 className={styles.panelTitle}>Блоки и задачи</h2><span className={styles.counter}>Задач: {tasks.length}</span></div>
        {!readOnly&&<Space.Compact style={{width:'100%',marginBottom:20}}>
          <Input maxLength={150} value={blockName} onChange={e=>setBlockName(e.target.value)} onPressEnter={saveBlock} placeholder={editingBlock?'Новое название блока':'Название нового блока'}/>
          <Button onClick={saveBlock}>{editingBlock?'Сохранить':'+ Блок'}</Button>
          {editingBlock&&<Button onClick={()=>{setEditingBlock(null);setBlockName('')}}>Отмена</Button>}
        </Space.Compact>}
        {blocks.map(block=><section key={block} className={styles.block}>
          <div className={styles.blockHeader}><strong>{block}</strong><Space wrap>
            {!readOnly&&<><Button size="small" type="text" onClick={()=>{setEditingBlock(block);setBlockName(block)}}>Переименовать</Button>
            <Button size="small" danger type="text" disabled={blocks.length===1||tasks.some(t=>t.blockName===block)} onClick={()=>removeBlock(block)}>Удалить</Button></>}
          </Space></div>
          <ul className={styles.taskList}>
            {tasks.filter(t=>t.blockName===block).map(task=><li key={task.id} className={task.id===selectedId?`${styles.task} ${styles.taskActive}`:styles.task} onClick={()=>selectTask(task)}>
              <span className={styles.dot}/><div style={{flex:1}}><div>{task.title}</div><div className={styles.role}>{task.role} · {task.dueDays} дн.</div></div>
              {!readOnly&&<Popconfirm title="Удалить задачу?" onConfirm={()=>{setTasks(old=>old.filter(t=>t.id!==task.id));if(selectedId===task.id)resetForm(block)}}><Button size="small" type="text" danger onClick={e=>e.stopPropagation()}>×</Button></Popconfirm>}
            </li>)}
          </ul>
          {!readOnly&&<Button className={styles.addButton} onClick={()=>resetForm(block)}>+ Добавить задачу</Button>}
        </section>)}
      </section>
      <section className={styles.panel}>
        <h2 className={styles.panelTitle}>{selectedId?'Настройки задачи':'Новая задача'}</h2>
        <Form<FormValues> disabled={readOnly||save.isPending} form={form} layout="vertical" initialValues={{blockName:DEFAULT_BLOCK,dueDays:1}} onValuesChange={()=>setDirtyTask(true)} onFinish={handleFinish}>
          <Form.Item name="blockName" label="Блок" rules={[{required:true}]}><Select options={blocks.map(b=>({label:b,value:b}))}/></Form.Item>
          <Form.Item name="title" label="Название задачи" rules={[{required:true,whitespace:true,message:'Укажите название задачи'}]}><Input/></Form.Item>
          <Form.Item name="description" label="Описание"><Input.TextArea rows={3}/></Form.Item>
          <Form.Item name="role" label={mockMode?'Роль исполнителя':'Отдел исполнителя'} rules={[{required:true,whitespace:true,message:'Укажите отдел исполнителя'}]}>
            {mockMode?<Select options={roles?.map(r=>({value:r,label:r}))}/>:<AutoComplete placeholder="Выберите или введите отдел" options={roles?.map(r=>({value:r,label:r}))} filterOption={(input,option)=>String(option?.value??'').toLocaleLowerCase().includes(input.toLocaleLowerCase())}/>}
          </Form.Item>
          <Form.Item name="dueDays" label="Длительность от запуска проекта (дни)" rules={[{required:true,message:'Укажите длительность'},{type:'integer',min:1,max:3650,message:'Целое число от 1 до 3650 дней'}]}>
            <InputNumber min={1} max={3650} step={1} addonAfter="дн." style={{width:'100%'}}/>
          </Form.Item>
          {!readOnly&&<div className={styles.formActions}><Button onClick={()=>resetForm()}>Отменить</Button><Button type="primary" htmlType="submit">Сохранить задачу</Button></div>}
        </Form>
      </section>
    </div>
  </div>
}
