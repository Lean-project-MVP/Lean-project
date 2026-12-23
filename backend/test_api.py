"""Standalone integration checks, isolated temporary database. Run python test_api.py."""
import os, tempfile, subprocess, sys, secrets
from pathlib import Path
from io import BytesIO
from openpyxl import Workbook

def run():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['LEAN_JWT_SECRET']=secrets.token_hex(48)
        os.environ['LEAN_DATABASE_URL']='sqlite:///'+Path(tmp,'test.db').as_posix()
        subprocess.run([sys.executable,'seed.py'],check=True,cwd=Path(__file__).parent,env=os.environ)
        from fastapi.testclient import TestClient
        from app.main import app
        with TestClient(app) as c:
            count=0
            def req(method,path,status=200,who=None,**kw):
                nonlocal count
                if who: kw['headers']={'Authorization':'Bearer '+who}
                r=c.request(method,'/api'+path,**kw)
                assert r.status_code==status,(method,path,r.status_code,r.text)
                count+=1
                return r.json() if r.headers.get('content-type','').startswith('application/json') else r.content
            def login(email,password='LeanDemo2026!'):
                return req('POST','/auth/login',who=None,json={'login':email,'password':password})['token']
            expert,admin,rp,head,emp=[login(x+'@test.ru') for x in ['rck','adm','rp','head','emp']]
            req('GET','/projects',401)
            assert c.get('/api/projects',headers={'X-User-Id':'3'}).status_code==401
            req('POST','/auth/login',401,json={'login':'rp@test.ru','password':'wrong'})
            req('GET','/users',who=admin)
            req('GET','/profile',who=emp)
            req('GET','/projects',who=rp)
            ent=req('POST','/enterprises',201,admin,json={'name':'Завод 2','region':'Тест'})['id']
            book=Workbook(); ws=book.active;ws.append(['ФИО','Email','Роль','Отдел']);ws.append(['РП 2','rp2@test.ru','РП','']);ws.append(['Сотрудник 2','emp2@test.ru','Сотрудник','Цех 2']);buf=BytesIO();book.save(buf)
            def imported(expected): return req('POST',f'/enterprises/{ent}/import',expected,admin,files={'file':('employees.xlsx',buf.getvalue())},data={'password':'Initial1234!'})
            assert imported(200)['created']==2
            imported(422)
            rp2=login('rp2@test.ru','Initial1234!'); emp2=login('emp2@test.ru','Initial1234!')
            emp2id=req('GET',f'/enterprises/{ent}/users',who=rp2)[1]['id']
            req('PUT',f'/users/{emp2id}',who=admin,json={'full_name':'Сотрудник 2 (ред.)','email':'emp2@test.ru','role':'Сотрудник','enterprise_id':ent,'department':'Цех 2'})
            req('POST','/users',201,admin,json={'full_name':'Новый сотрудник','email':'new@test.ru','role':'Сотрудник','enterprise_id':1,'department':'Цех №1','password':'Initial1234!'})
            new_token=login('new@test.ru','Initial1234!')
            new_id=next(x['id'] for x in req('GET','/users',who=admin) if x['email']=='new@test.ru')
            req('DELETE',f'/users/{new_id}',204,admin)
            req('GET','/profile',401,new_token)
            req('POST','/auth/login',401,json={'login':'new@test.ru','password':'Initial1234!'})
            req('GET','/tasks',403,expert)
            req('POST','/templates',403,rp,json={'name':'Недоступно'})
            tpl=req('POST','/templates',201,expert,json={'name':'Проверка MVP','description':'Тест'})['id']
            req('GET',f'/templates/{tpl}/tasks',403,rp)
            req('POST','/projects',400,rp,json={'template_id':tpl,'name':'Черновой шаблон'})
            task_data={'name':'Аудит','target_department':'Цех №1','duration_days':2}
            req('PUT',f'/templates/{tpl}',who=expert,json={'tasks':[task_data]})
            req('PUT',f'/templates/{tpl}',who=expert,json={'tasks':[dict(task_data,name='Аудит исправлен')],'status':'Опубликован'})
            req('PUT',f'/templates/{tpl}',400,expert,json={'tasks':[task_data]})
            assert 'Цех №1' in req('GET','/templates/departments',who=expert)
            assert any(x['id']==tpl for x in req('GET','/templates',who=rp))
            p=req('POST','/projects',201,rp,json={'template_id':tpl,'name':'Проверка','description':'Реальное описание'})
            assert p['description']=='Реальное описание';pid=p['id']
            t=req('GET',f'/projects/{pid}',who=rp)['tasks'][0];tid=t['id'];assert t['assigned_user_id']==4
            req('GET',f'/projects/{pid}',403,rp2)
            req('PATCH',f'/tasks/{tid}/assign',403,rp2,json={'assigned_user_id':5})
            req('PATCH',f'/tasks/{tid}/assign',403,rp,json={'assigned_user_id':emp2id})
            req('PATCH',f'/tasks/{tid}/status',400,head,json={'status':'В работе'})
            assert not req('GET','/tasks',who=head)
            req('PATCH',f'/projects/{pid}/start',who=rp)
            req('PATCH',f'/projects/{pid}/complete',400,rp)
            assert req('GET','/tasks/department',who=head)[0]['id']==tid
            req('PATCH',f'/tasks/{tid}/assign',who=head,json={'assigned_user_id':5})
            other=req('POST','/users',201,admin,json={'full_name':'Начальник другого отдела','email':'otherhead@test.ru','role':'Начальник отдела','enterprise_id':1,'department':'Другой отдел','password':'Initial1234!'})['id']
            other_head=login('otherhead@test.ru','Initial1234!')
            assert not req('GET','/tasks/department',who=other_head)
            req('GET',f'/tasks/{tid}',403,other_head)
            req('DELETE','/users/4',409,admin)
            req('PATCH',f'/tasks/{tid}/assign',403,head,json={'assigned_user_id':other})
            assert req('GET','/tasks',who=emp)[0]['id']==tid
            assert req('GET','/notifications',who=emp)
            req('PATCH',f'/tasks/{tid}/status',403,emp2,json={'status':'В работе'})
            req('PATCH',f'/tasks/{tid}/status',who=emp,json={'status':'В работе'})
            file=req('POST',f'/tasks/{tid}/files',who=emp,files={'file':('report.txt',b'MVP report')})
            req('GET',f'/tasks/{tid}/files/{file["id"]}',403,emp2)
            assert req('GET',f'/tasks/{tid}/files/{file["id"]}',who=head)==b'MVP report'
            req('PATCH',f'/tasks/{tid}/status',who=emp,json={'status':'На проверке у начальника отдела'})
            req('PATCH',f'/tasks/{tid}/status',403,emp,json={'status':'Выполнено'})
            assert req('PATCH',f'/tasks/{tid}/status',who=head,json={'status':'В работе'})['status']=='На доработке'
            assert req('GET','/notifications',who=emp)
            req('PATCH',f'/tasks/{tid}/status',who=emp,json={'status':'На проверке у начальника отдела'})
            req('PATCH',f'/tasks/{tid}/status',403,rp,json={'status':'Выполнено'})
            req('PATCH',f'/tasks/{tid}/status',403,head,json={'status':'Выполнено'})
            req('PATCH',f'/tasks/{tid}/status',who=head,json={'status':'На проверке у РП'})
            assert req('GET',f'/projects/{pid}',who=rp)['progress']==0
            assert req('PATCH',f'/tasks/{tid}/status',who=rp,json={'status':'В работе'})['status']=='На доработке'
            req('PATCH',f'/tasks/{tid}/status',who=emp,json={'status':'На проверке у начальника отдела'})
            req('PATCH',f'/tasks/{tid}/status',who=head,json={'status':'На проверке у РП'})
            req('PATCH',f'/tasks/{tid}/status',who=rp,json={'status':'Выполнено'})
            assert req('PATCH',f'/projects/{pid}/complete',who=rp)['progress']==100
            p2=req('POST','/projects',201,rp2,json={'template_id':tpl,'name':'Красная задача'})['id']
            t2=req('GET',f'/projects/{p2}',who=rp2)['tasks'][0];assert t2['assigned_user_id'] is None
            req('PATCH',f'/projects/{p2}/start',400,rp2)
            h2=req('POST','/users',201,admin,json={'full_name':'Начальник 2','email':'head2@test.ru','role':'Начальник отдела','enterprise_id':ent,'department':'Цех 2','password':'Initial1234!'})['id']
            req('PATCH',f'/tasks/{t2["id"]}/assign',who=rp2,json={'assigned_user_id':h2})
            req('PATCH',f'/projects/{p2}/start',who=rp2)
            head2=login('head2@test.ru','Initial1234!')
            id2=t2['id']
            req('PATCH',f'/tasks/{id2}/assign',who=head2,json={'assigned_user_id':h2})
            req('PATCH',f'/tasks/{id2}/status',who=head2,json={'status':'В работе'})
            assert req('PATCH',f'/tasks/{id2}/status',who=head2,json={'status':'На проверке у начальника отдела'})['status']=='На проверке у РП'
            req('PATCH',f'/tasks/{id2}/status',403,head2,json={'status':'Выполнено'})
            req('PATCH',f'/tasks/{id2}/status',who=rp2,json={'status':'Выполнено'})
            req('POST','/users',422,admin,json={'full_name':'Без отдела','email':'bad@test.ru','role':'Сотрудник','enterprise_id':ent,'password':'Initial1234!'})
            req('POST','/users',409,admin,json={'full_name':'Дубль начальника','email':'duplicate@test.ru','role':'Начальник отдела','enterprise_id':ent,'department':'цех 2','password':'Initial1234!'})
            assert len(req('GET','/projects',who=expert))==2
            method=login('method@test.ru')
            assert req('GET','/profile',who=method)['role']=='methodologist'
            req('GET','/projects',403,method)
            req('GET','/tasks',403,method)
            m=req('POST','/templates',201,method,json={'name':'Методология с блоками'})['id']
            req('GET',f'/templates/{m}',403,expert)
            req('GET',f'/templates/{m}',403,rp)
            base={'name':'Задача','target_department':'Цех №1','duration_days':2,'block_name':'Разработка'}
            req('PUT',f'/templates/{m}',422,method,json={'tasks':[dict(base,duration_days=1.5)],'blocks':['Разработка']})
            req('PUT',f'/templates/{m}',422,method,json={'tasks':[base],'blocks':['Тестирование']})
            blocks=['Разработка','Тестирование']
            tasks=[dict(base,name=f'Задача {i}',block_name=blocks[i//3]) for i in range(5)]
            req('PUT',f'/templates/{m}',403,method,json={'tasks':tasks,'blocks':blocks,'status':'Опубликован'})
            req('PUT',f'/templates/{m}',who=method,json={'tasks':tasks,'blocks':blocks})
            assert req('GET',f'/templates/{m}',who=method)['blocks']==blocks
            req('PUT',f'/templates/{m}',who=method,json={'tasks':tasks,'blocks':blocks,'status':'На проверке'})
            assert any(n['path']==f'/templates/{m}' for n in req('GET','/notifications',who=expert))
            req('PUT',f'/templates/{m}',403,method,json={'tasks':tasks,'blocks':blocks})
            req('GET',f'/templates/{m}',403,rp)
            tasks[0]['name']='Исправлено экспертом'
            req('PUT',f'/templates/{m}',who=expert,json={'tasks':tasks,'blocks':blocks})
            assert req('GET',f'/templates/{m}',who=expert)['status']=='На проверке'
            req('PATCH',f'/templates/{m}/publish',403,method)
            req('PATCH',f'/templates/{m}/publish',who=expert)
            assert req('GET',f'/templates/{m}/tasks',who=rp)[0]['name']=='Исправлено экспертом'
            # Second eligible staff member; inactive and other departments excluded.
            b=req('POST','/users',201,admin,json={'full_name':'Второй сотрудник','email':'balance@test.ru','role':'Сотрудник','enterprise_id':1,'department':'Цех №1','password':'Initial1234!'})['id']
            p3=req('POST','/projects',201,rp,json={'template_id':m,'name':'Балансировка'})['id']
            draft=req('GET',f'/projects/{p3}',who=rp)['tasks']
            assert all(t['assigned_user_id']==4 for t in draft)
            req('PATCH',f'/projects/{p3}/start',who=rp)
            running=req('GET',f'/projects/{p3}',who=rp)['tasks']
            assert [t['assigned_user_id'] for t in running]==[5,b,5,b,5]
            assert [t['block_name'] for t in running]==['Разработка']*3+['Тестирование']*2
            # Next launch counts unfinished assignments in other running projects.
            p4=req('POST','/projects',201,rp,json={'template_id':m,'name':'Балансировка 2'})['id']
            req('PATCH',f'/projects/{p4}/start',who=rp)
            newer=req('GET',f'/projects/{p4}',who=rp)['tasks']
            assert newer[0]['assigned_user_id']==b
            req('PATCH',f'/tasks/{newer[0]["id"]}/assign',who=head,json={'assigned_user_id':5})
            assert req('GET',f'/tasks/{newer[0]["id"]}',who=head)['assigned_user_id']==5
            # Head-only department fallback.
            orphan=req('POST','/templates',201,expert,json={'name':'Отдел без сотрудников'})['id']
            req('PUT',f'/templates/{orphan}',who=expert,json={'tasks':[dict(base,block_name='Основной блок',target_department='Другой отдел')],'status':'Опубликован'})
            fallback=req('POST','/projects',201,rp,json={'template_id':orphan,'name':'Проверка резерва'})['id']
            req('PATCH',f'/projects/{fallback}/start',who=rp)
            assert req('GET',f'/projects/{fallback}',who=rp)['tasks'][0]['assigned_user_id']==other
            import sqlite3
            with sqlite3.connect(Path(tmp,'test.db')) as saved:
                assert saved.execute('SELECT status FROM projects WHERE id=?',(pid,)).fetchone()[0]=='COMPLETED'
                assert saved.execute('SELECT content FROM artifacts WHERE task_id=?',(tid,)).fetchone()[0]==b'MVP report'
            print(f'PASS: {count} HTTP checks plus X-User-Id rejection and direct SQLite persistence checks')
if __name__=='__main__': run()
