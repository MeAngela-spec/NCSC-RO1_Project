"""Complete paper slips, worksheet-owned choices and independent typed references."""
import copy
import io
import json
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from lxml import etree

from desktop_runtime import HostService
from self_check import Client
from register_catalog import CATALOG,definition,source_mapping
from worksheet_rules import INTERNAL_STATUSES

NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}

class SlipWorksheetTests(unittest.TestCase):
    def setUp(self):
        old=sys.modules.pop('app',None)
        def restore():
            sys.modules.pop('app',None)
            if old is not None:sys.modules['app']=old
        self.addCleanup(restore)
        self.tmp=tempfile.TemporaryDirectory(prefix='ncsc-slip-rule-tests-');self.addCleanup(self.tmp.cleanup)
        self.service=HostService(Path(self.tmp.name)/'data',port=0,address='127.0.0.1');self.service.start();self.addCleanup(self.service.stop)
        self.app=self.service.backend;self.admin=Client(self.service.local_url)
        self.admin.request('/api/setup',{'username':'fixture.records','name':'Fictional records officer','password':'fixture-password-123'});self.admin.csrf=self.admin.request('/api/me')['csrf']
    def create(self,key='external-4',extra=None,**body):
        item=definition(key);m=source_mapping(item['columns']);cells={m['subject']:'Fictional controlled correspondence',m['assigned']:'OPS',m['hard']:'2020-01-02'}
        cells.update(extra or {})
        result=self.admin.request('/api/new',{'register_key':key,'cells':cells,**body})
        return self.admin.request('/api/record/'+result['id'])
    def user(self,username='fixture.ops'):
        self.admin.request('/api/users',{'username':username,'name':'Fictional personnel '+username,'department':'OPS','role':'staff','password':'fixture-password-123'})
        person=next(u for u in self.admin.request('/api/users') if u['username']==username)
        client=Client(self.service.local_url);client.request('/api/login',{'username':username,'password':'fixture-password-123'});client.csrf=client.request('/api/me')['csrf']
        return person,client
    def xml(self,records,edits=None):
        with self.app.connect() as c:
            raw=self.app.batch_document(c,[self.app.get_record(c,r['id']) for r in records],'combined',edits)
        with ZipFile(io.BytesIO(raw)) as z:return etree.fromstring(z.read('word/document.xml'))
    def edits(self,draft):
        allowed={'id','version','row_key','from','to','date','time','note','sign','received'}
        return {'subject':draft['subject'],'rows':[{k:v for k,v in r.items() if k in allowed} for r in draft['rows']]}
    def test_status_profiles_follow_workbook_validation_and_staff_save_keeps_literal_values(self):
        person,staff=self.user()
        catalog=self.admin.request('/api/register-catalog');self.assertEqual(len(catalog),23)
        for key,choices in [('internal-1',INTERNAL_STATUSES),('internal-2',INTERNAL_STATUSES),('external-1',['Completed','Ongoing','Pending']),('external-4',['completed','ongoing']),('external-3',['Completed','Ongoing'])]:
            self.assertEqual(next(t for t in catalog if t['key']==key)['status_options'],choices)
            row=self.create(key);status=row['mappings']['status']
            for value in choices:
                before=staff.request('/api/record/'+row['id'])
                staff.request('/api/save',{'id':row['id'],'version':before['version'],'cells':{**before['cells'],status:value}})
                self.assertEqual(staff.request('/api/record/'+row['id'])['cells'][status],value)
    def test_typed_references_increment_per_prefix_and_year_without_rewriting_imports(self):
        year=datetime.now().year
        expected=[('external-4','OO'),('external-3','MEMO'),('external-7','CO'),('external-14','MEMO-AO'),('external-17','CL'),('external-18','CF'),('external-19','MC'),('external-20','OUT'),('external-21','JA')]
        for key,prefix in expected:
            row=self.create(key);ref=row['cells'][row['mappings']['reference']]
            self.assertEqual(ref,f'RO1-{prefix}-{year}-00001');self.assertEqual(row['year'],str(year))
        second=self.create('external-4');self.assertEqual(second['cells']['Reference No'],f'RO1-OO-{year}-00002')
        other_memo=self.create('external-1');self.assertEqual(other_memo['cells']['Reference No'],f'RO1-MEMO-{year}-00002')
        raw=('Subject,Reference No,Assigned to\nFictional preserved import,RO1-OO-'+str(year)+'-0042,OPS\n').encode()
        p=self.admin.request('/api/preview',{'target_kind':'external','target_key':'external-4'},upload=('Fictional imported orders.csv',raw));self.admin.request('/api/import',{'token':p['token'],'datasets':[{'index':0,'mappings':p['datasets'][0]['mappings']}]})
        next_row=self.create('external-4');self.assertEqual(next_row['cells']['Reference No'],f'RO1-OO-{year}-00043')
        self.app.init();self.assertTrue(any(r['cells'].get('Reference No')==f'RO1-OO-{year}-0042' for r in self.admin.request('/api/register')))
        with patch.object(self.app,'datetime') as clock:
            clock.now.return_value=datetime(2044,1,2,9,0);reset=self.create('external-4')
            self.assertEqual(reset['cells']['Reference No'],'RO1-OO-2044-00001')
        # Travel Orders keep the separately approved month-reset subject sequence.
        travel=self.admin.request('/api/new',{'register_key':'internal-2','travel_month':'2026-11','cells':{}})
        self.assertEqual(self.admin.request('/api/record/'+travel['id'])['cells']['SUBJECT'],'TRAVEL ORDER NO. 2026-11-01')
    def test_concurrent_number_allocation_is_unique(self):
        def add(i):
            client=Client(self.service.local_url);client.request('/api/login',{'username':'fixture.records','password':'fixture-password-123'});client.csrf=client.request('/api/me')['csrf']
            result=client.request('/api/new',{'register_key':'external-4','cells':{'Subject':'Fictional parallel order '+str(i)}})
            return client.request('/api/record/'+result['id'])['cells']['Reference No']
        with ThreadPoolExecutor(max_workers=4) as pool:refs=list(pool.map(add,range(4)))
        self.assertEqual(set(refs),{f'RO1-OO-{datetime.now().year}-{i:05d}' for i in range(1,5)})
    def test_complete_grid_codes_drn_notes_and_automatic_time_for_shared_and_individual(self):
        p1,_=self.user();p2,_=self.user('fixture.ops.second')
        row=self.create('external-4',extra={**{'Requested Actions':'4 - Appropriate Staff Action'},**{h:'4 - Appropriate Staff Action' for h in definition('external-4')['columns'] if h.lower().startswith('action taken')}},assignments=[{'division':'OPS','user_ids':[p1['id'],p2['id']]}])
        draft=self.admin.request('/api/slip-draft',{'ids':[row['id']]});self.assertEqual([r['to'] for r in draft['rows']],['OPS','OPS']);self.assertEqual(len(draft['action_options']),9)
        import routing
        with patch.object(routing,'datetime',wraps=datetime) as clock:
            clock.now.return_value=datetime(2026,12,15,10,17);root=self.xml([row])
        table=root.findall('w:body/w:tbl',NS)[1];rows=table.findall('w:tr',NS)
        self.assertEqual(len(rows),13)
        cells=[[''.join(cell.xpath('.//w:t/text()',namespaces=NS)) for cell in r.findall('w:tc',NS)] for r in rows[2:]]
        for values in cells[:2]:
            self.assertEqual(values[0],'ORD');self.assertEqual(values[2],'OPS');self.assertEqual(values[4],'10:17 AM');self.assertEqual(values[5],'4 - Appropriate Staff Action')
        self.assertTrue(all(not any(values) for values in cells[2:]));text=' '.join(root.xpath('.//w:t/text()',namespaces=NS))
        self.assertNotIn('BATCH',text);self.assertIn('DRN',text);self.assertIn(row['cells']['Reference No'],text)
        self.assertNotIn('Fictional personnel',text);self.assertNotIn('ORD 1',text);self.assertNotIn('ORD 2',text)
        with self.app.connect() as c:raw=self.app.filled_docx(self.app.get_record(c,row['id']),[])
        with ZipFile(io.BytesIO(raw)) as z:self.assertEqual(len(etree.fromstring(z.read('word/document.xml')).findall('w:body/w:tbl',NS)[1].findall('w:tr',NS)),13)
    def test_single_slip_edits_added_rows_validate_and_do_not_change_records(self):
        row=self.create();draft=self.admin.request('/api/slip-draft',{'ids':[row['id']]});self.assertEqual(len(draft['rows']),1)
        edits=self.edits(draft);edits['rows'][0].update(date='2026-12-20',time='02:45 PM',note='5 - Comment/Recommendation')
        edits['rows'].append({'id':row['id'],'version':row['version'],'row_key':row['id']+':extra-1','from':'OPS','to':'AFS','date':'2026-12-21','time':'','note':'Fictional additional instruction'})
        root=self.xml([row],edits);text=' '.join(root.xpath('.//w:t/text()',namespaces=NS));self.assertIn('02:45 PM',text);self.assertIn('Fictional additional instruction',text)
        saved=self.admin.request('/api/record/'+row['id']);self.assertEqual(saved['cells'],row['cells']);self.assertEqual(saved['version'],row['version'])
        for field,bad in [('date','2026-02-30'),('time','24:89 AM'),('reference','FORGED')]:
            invalid=copy.deepcopy(edits);invalid['rows'][0][field]=bad
            self.admin.request('/api/print-job',{'ids':[row['id']],'draft':invalid},expected=400)
        invalid=copy.deepcopy(edits);invalid['rows'][1]['id']='unselected-record'
        self.admin.request('/api/print-job',{'ids':[row['id']],'draft':invalid},expected=400)
        invalid=copy.deepcopy(edits);invalid['rows'][0]['version']=0
        self.admin.request('/api/print-job',{'ids':[row['id']],'draft':invalid},expected=400)
    def test_continuation_pages_keep_all_blank_template_rows(self):
        from routing import combined_sheet
        raw=combined_sheet(Path('templates/routing-slip.docx'),[{'from':'ORD','to':'OPS','reference':'RO1-OO-2026-00001','note':'Fictional long instruction '*120}],subject='Fictional print continuation')
        with ZipFile(io.BytesIO(raw)) as z:root=etree.fromstring(z.read('word/document.xml'))
        tables=root.findall('w:body/w:tbl',NS);routing_tables=tables[1::3];self.assertGreater(len(routing_tables),1)
        self.assertTrue(all(len(t.findall('w:tr',NS))==13 for t in routing_tables))
        for table in tables[0::3]:self.assertIn('RO1-OO-2026-00001',' '.join(table.xpath('.//w:t/text()',namespaces=NS)))
        with self.assertRaises(ValueError):combined_sheet(Path('templates/routing-slip.docx'),[{'note':'Fictional long instruction '*120}]*200)

    def test_print_conversion_releases_database_connections_and_targeted_reads_stay_batched(self):
        import sqlite3
        rows=[self.create('external-4') for _ in range(3)]
        with self.app.connect() as c:
            queries=[];c.set_trace_callback(queries.append)
            batch=self.app.prepare_record_batch(c,record_ids=[r['id'] for r in rows[:2]])
            self.assertEqual(set(batch['rows']),{r['id'] for r in rows[:2]})
            for row in rows[:2]:self.assertEqual(self.app.get_record(c,row['id'])['cells'],row['cells'])
            self.assertLessEqual(len(queries),12)
        opened=[];connect=self.app.connect
        def tracked():
            connection=connect();opened.append(connection);return connection
        def render(document):
            self.assertTrue(document.startswith(b'PK'))
            for connection in opened:
                with self.assertRaises(sqlite3.ProgrammingError):connection.execute('SELECT 1')
            return b'%PDF-fictional conversion boundary test'
        with patch.object(self.app,'connect',side_effect=tracked),patch.object(self.app,'render_slip_pdf',side_effect=render):
            content=self.admin.request('/api/print-batch',{'ids':[r['id'] for r in rows],'mode':'combined'})
            self.assertTrue(content.startswith(b'%PDF'))
