import { deadlineLabel } from '../../../shared/ui/deadline'
import { apiDownload } from '../../../shared/api/client'
import { mockMode } from '../../../shared/api/mode'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Alert, Button, Input, Pagination, Select, Tabs, Upload, message } from 'antd'
import { StatusBadge } from '../../../shared/ui/StatusBadge'
import { useDebouncedValue } from '../../../shared/hooks/useDebouncedValue'
import { useProfile } from '../../profile/hooks'
import { useCompleteMyTask, useMyTasks } from './hooks'
import type { MyTask, MyTaskDeadline, MyTaskStatus, MyTaskTab } from './types'
import styles from './MyTasksPage.module.css'

const PAGE_SIZE = 3

const STATUS_META: Record<MyTaskStatus, { label: string; tone: 'green' | 'yellow' | 'gray' }> = {
  not_started: { label: "Не начато", tone: "gray" },
  in_progress: { label: 'В работе', tone: 'green' },
  review: { label: 'На проверке у начальника', tone: 'yellow' },
  rp_review: { label: 'На проверке у РП', tone: 'yellow' },
  rework: { label: 'На доработке', tone: 'yellow' },
  done: { label: 'Выполнено', tone: 'gray' },
}

const DEADLINE_OPTIONS: Array<{ value: MyTaskDeadline; label: string }> = [
  { value: 'overdue', label: 'Просрочены' },
  { value: 'week', label: 'На этой неделе' },
  { value: 'later', label: 'Позже' },
]

export function MyTasksPage() {
  const navigate = useNavigate()
  const { data: profile } = useProfile()
  const isHead = profile?.role === 'head'

  const [tab, setTab] = useState<MyTaskTab>('active')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<MyTaskStatus>()
  const [deadline, setDeadline] = useState<MyTaskDeadline>()
  const [page, setPage] = useState(1)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [reportFile,setReportFile] = useState<File>()
  const [reportFileName, setReportFileName] = useState<string>()

  const debouncedSearch = useDebouncedValue(search)

  const { data, isFetching, isError, error, refetch } = useMyTasks({
    tab,
    search: debouncedSearch || undefined,
    status,
    deadline,
    page,
    pageSize: PAGE_SIZE,
  })
  const selected = data?.items.find(t=>t.id===selectedId)
  const complete = useCompleteMyTask()

  const selectTask = (task: MyTask) => {
    setSelectedId(task.id)
    setReportFileName(undefined)
    setReportFile(undefined)
  }

  const handleComplete = () => {
    if (!selected) return
    complete.mutate(
      { id: selected.id, reportFileName, file:reportFile },
      {
        onSuccess: () => {
          message.success(mockMode ? 'Задача выполнена' : 'Статус изменён')
          setSelectedId(null)
        },
        onError: (e) => message.error(e.message),
      },
    )
  }

  return (
    <div>
      <Tabs
        activeKey={tab}
        onChange={(key) => {
          if (key === 'department') {
            navigate('/tasks/department')
            return
          }
          setTab(key as MyTaskTab)
          setSelectedId(null)
          setPage(1)
        }}
        items={[
          { key: 'active', label: 'Мои задачи' },
          { key: 'history', label: 'История' },
          ...(isHead ? [{ key: 'department', label: 'Задачи отдела' }] : []),
        ]}
      />

      <div className={styles.filters}>
        <Input
          className={styles.search}
          placeholder="Поиск по задачам..."
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(1)
          }}
          allowClear
        />
        <div className={styles.selects}>
          <Select
            className={styles.select}
            placeholder="Все статусы"
            allowClear
            value={status}
            onChange={(v) => {
              setStatus(v)
              setPage(1)
            }}
            options={Object.entries(STATUS_META).map(([value, m]) => ({
              value,
              label: m.label,
            }))}
          />
          <Select
            className={styles.select}
            placeholder="Все сроки"
            allowClear
            value={deadline}
            onChange={(v) => {
              setDeadline(v)
              setPage(1)
            }}
            options={DEADLINE_OPTIONS}
          />
        </div>
      </div>

      {isError && <Alert showIcon type="error" message={error?.message ?? "Не удалось загрузить данные"} action={<Button size="small" onClick={() => void refetch()}>Повторить</Button>} />}
      {data && data.items.length === 0 && !isFetching && <p>Задачи не найдены</p>}

      <div className={selected ? `${styles.layout} ${styles.withPanel}` : styles.layout}>
        <div>
          <div className={styles.list} style={{ opacity: isFetching ? 0.6 : 1 }}>
            {data?.items.map((t) => {
              const meta = STATUS_META[t.status]
              const active = selected?.id === t.id
              return (
                <div
                  key={t.id}
                  className={active ? `${styles.card} ${styles.cardActive}` : styles.card}
                  onClick={() => selectTask(t)}
                >
                  <div className={styles.cardTitle}>{t.title}</div>
                  <div className={styles.cardProject}>Проект: {t.projectName}{t.blockName?" · "+t.blockName:""}</div>
                  <StatusBadge label={meta.label} tone={meta.tone} />
                  <div className={styles.cardDue}>{deadlineLabel(t.dueDate,t.status==='done')}</div>
                </div>
              )
            })}
          </div>

          <div className={styles.pagination}>
            <Pagination
              current={page}
              pageSize={PAGE_SIZE}
              total={data?.total ?? 0}
              onChange={setPage}
              showSizeChanger={false}
              hideOnSinglePage
            />
          </div>
        </div>

        {selected && (
          <aside className={styles.panel}>
            <div className={styles.panelHeader}>
              <h2 className={styles.panelTitle}>Детали задачи</h2>
              <Button type="text" onClick={() => setSelectedId(null)}>
                ✕
              </Button>
            </div>

            <div className={styles.taskName}>{selected.title}</div>
            <div className={styles.muted}>Проект: {selected.projectName}{selected.blockName?" · "+selected.blockName:""}</div>

            <div className={styles.label}>Описание</div>
            <div>{selected.description}</div>

            <div className={styles.label}>Срок выполнения</div>
            <div>{deadlineLabel(selected.dueDate,selected.status==='done')}</div>

            <div className={styles.label}>Постановщик</div>
            <div>{selected.assignerName}</div>

            <div className={styles.label}>Файлы</div>
            <div className={styles.files}>
              {selected.files.length === 0 && <span className={styles.muted}>Нет файлов</span>}
              {selected.files.map((f) => (
                <div key={f.name}>
                  <div>{f.id ? <Button type="link" onClick={()=>void apiDownload(`/tasks/${selected.id}/files/${f.id}`,f.name).catch(e=>message.error(e.message))}>{f.name}</Button> : f.name}</div>
                  <div className={styles.muted}>{f.size}</div>
                </div>
              ))}
            </div>

            {(mockMode ? selected.status !== 'done' : ['not_started','in_progress','rework'].includes(selected.status)) && (
              <>
                <div className={styles.label}>Отчет о выполнении</div>
                <Upload.Dragger disabled={!mockMode && !['in_progress','rework'].includes(selected.status)}
                  key={selected.id}
                  maxCount={1}
                  beforeUpload={(file) => {
                    setReportFileName(file.name)
                    setReportFile(file)
                    return false // файл отправляется при сдаче задачи
                  }}
                  onRemove={() => {setReportFileName(undefined);setReportFile(undefined)}}
                >
                  <p>Перетащите файл сюда или выберите файл</p>
                </Upload.Dragger>

                <Button
                  type="primary"
                  block
                  className={styles.complete}
                  loading={complete.isPending}
                  onClick={handleComplete}
                >
                  {mockMode ? 'Выполнено' : selected.status==='not_started' ? 'Начать работу' : isHead ? 'Отправить РП на проверку' : 'Отправить начальнику на проверку'}
                </Button>
              </>
            )}
          </aside>
        )}
      </div>
    </div>
  )
}