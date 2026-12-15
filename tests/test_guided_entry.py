"""Guided worksheet creation and constant-query loading with isolated fictional data."""
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

from desktop_runtime import HostService
from self_check import Client
from register_catalog import CATALOG

class GuidedEntryTests(unittest.TestCase):
    def setUp(self):
        old=sys.modules.pop('app',None)
        def restore():
            sys.modules.pop('app',None)
            if old is not None:sys.modules['app']=old
        self.addCleanup(restore)
        self.tmp=tempfile.TemporaryDirectory(prefix='ncsc-guided-tests-');self.addCleanup(self.tmp.cleanup)
        self.service=HostService(Path(self.tmp.name)/'data',port=0,address='127.0.0.1');self.service.start();self.addCleanup(self.service.stop)
        self.backend=self.service.backend
        self.admin=Client(self.service.local_url)
        self.admin.request('/api/setup',{'username':'fixture.guided','name':'Fictional records officer','password':'fixture-password-123'})
        self.admin.csrf=self.admin.request('/api/me')['csrf']
    def test_all_original_worksheets_save_every_field_without_extra_columns(self):
        for item in CATALOG:
            with self.subTest(worksheet=item['key']):
                cells={h:'Fictional original '+h for h in item['columns']}
                mapping=self.backend.source_mapping(item['columns'])
                if mapping.get('assigned'):cells[mapping['assigned']]='OPS'
                if mapping.get('status'):cells[mapping['status']]='Pending'
                payload={'register_key':item['key'],'cells':cells}
                if item['key']=='internal-1':payload['internal_direction']='outgoing'
                saved=self.admin.request('/api/new',payload)
                record=self.admin.request('/api/record/'+saved['id'])
                self.assertEqual(record['columns'],item['columns']);self.assertEqual(record['cells'],cells)
                self.assertEqual(record['register_key'],item['key']);self.assertEqual(record['register_kind'],item['kind'])
    def test_worksheet_source_retains_bytes_comments_named_recipients_and_retry(self):
        self.admin.request('/api/users',{'username':'fixture.ops','name':'Fictional OPS member','department':'OPS','role':'staff','password':'fixture-password-123'})
        uid=next(u['id'] for u in self.admin.request('/api/users') if u['username']=='fixture.ops')
        raw=b'SUBJECT,FROM,Status\nFictional reviewed source,AFS,For Comment\n'
        draft=self.admin.request('/api/document-draft',{},upload=('Fictional source.csv',raw))
        payload={'register_key':'internal-1','internal_direction':'incoming','source_token':draft['token'],'source_row':0,
            'cells':{'SUBJECT':'Fictional reviewed source','FROM':'AFS','Status':'For Comment'},'comment_text':'Fictional review comments',
            'assignments':[{'division':'OPS','user_ids':[uid]},{'division':'AFS','user_ids':[]}]}
        saved=self.admin.request('/api/new',payload);record=self.admin.request('/api/record/'+saved['id'])
        self.assertEqual(record['comment_text'],payload['comment_text']);self.assertEqual(record['assignments'],payload['assignments'])
        self.assertEqual(record['source']['filename'],'Fictional source.csv')
        file=next(f for f in record['files'] if f['name']=='Fictional source.csv')
        self.assertEqual(self.admin.request('/api/file/'+file['id']),raw)
        self.assertEqual(self.admin.request('/api/new',payload),saved)
        bad={**payload,'source_token':None,'assignments':[{'division':'ORD','user_ids':[uid]}]}
        self.admin.request('/api/new',bad,expected=400)
        self.assertEqual(len(self.admin.request('/api/register')),1)
    def test_bulk_loading_matches_details_permissions_receipts_and_revisions(self):
        people={}
        for code in ['OPS','AFS']:
            username='fixture.'+code.lower()
            self.admin.request('/api/users',{'username':username,'name':'Fictional '+code,'department':code,'role':'staff','password':'fixture-password-123'})
            client=Client(self.service.local_url);client.request('/api/login',{'username':username,'password':'fixture-password-123'});client.csrf=client.request('/api/me')['csrf'];people[code]=client
        ops=next(u['id'] for u in self.admin.request('/api/users') if u['username']=='fixture.ops')
        ids=[]
        for groups in [[{'division':'OPS','user_ids':[ops]}],[{'division':'OPS','user_ids':[]},{'division':'AFS','user_ids':[]}],[]]:
            ids.append(self.admin.request('/api/new',{'register_key':'internal-1','cells':{'SUBJECT':'Fictional permission check'},'assignments':groups})['id'])
        record=people['OPS'].request('/api/record/'+ids[1]);people['OPS'].request('/api/acknowledge',{'id':record['id'],'version':record['version']})
        for client in [self.admin,*people.values()]:
            listed=client.request('/api/register');compact=client.request('/api/register?compact=1')
            self.assertEqual([r['id'] for r in compact],[r['id'] for r in listed])
            for row in listed:
                detail=client.request('/api/record/'+row['id'])
                for key in ['cells','assignments','needs_classification','is_new','can_acknowledge','acknowledged_at','personally_acknowledged_at']:
                    self.assertEqual(row[key],detail[key],key)
                reduced=next(r for r in compact if r['id']==row['id'])
                for key,value in reduced.items():self.assertEqual(value,row[key],key)
        self.assertEqual({r['id'] for r in people['AFS'].request('/api/register')},{ids[1]})
        with self.backend.connect() as c:
            expected={x['id']:self.backend.collection_revision(c,x['id']) for x in c.execute('SELECT id FROM collections')}
            self.backend.prepare_record_batch(c)
            self.assertEqual(expected,{cid:self.backend.collection_revision(c,cid) for cid in expected})
    def test_ten_thousand_documents_use_bounded_queries_and_compact_complete_lists(self):
        created=self.admin.request('/api/new',{'register_key':'internal-1','cells':{'SUBJECT':'Fictional load seed'}})
        with self.backend.connect() as c:
            cells=json.dumps({'SUBJECT':'Fictional workload '+('subject '*15),'DATE RECEIVED':'2026-01-01','FROM':'AFS','FORWARDED TO':'','Status':'Pending'})
            c.executemany('INSERT INTO records(id,collection_id,cells,version,created) VALUES(?,?,?,?,?)',
                [('load-'+str(i),created['collection'],cells,1,'2026-01-01T09:00:00') for i in range(9999)])
        with self.backend.connect() as c:
            queries=[];c.set_trace_callback(queries.append);self.backend.prepare_record_batch(c,deleted=False)
            for rid in c.record_batch['rows']:self.backend.get_record(c,rid)
            self.assertLessEqual(len(queries),12,'List hydration must not issue queries per record.')
        user=self.admin.request('/api/me')['user']
        with self.backend.connect() as c:
            ids=['load-'+str(i) for i in range(101)]
            selected=[{'id':rid,'version':1} for rid in ids]
            self.assertEqual(len(self.backend.selected_records(c,user,ids,10000)),101)
            self.assertEqual(len(self.backend.batch_records(c,user,selected,False)),101)
        # The batched validator must retain the 409 stale-selection contract.
        with self.backend.connect() as c:c.execute('UPDATE records SET deleted_at=? WHERE id=?',('2026-01-02','load-0'))
        with self.backend.connect() as c:
            with self.assertRaises(self.backend.StaleSelectionError):self.backend.batch_records(c,user,selected,False)
        with self.backend.connect() as c:c.execute('UPDATE records SET deleted_at=NULL WHERE id=?',('load-0',))
        measurements={}
        for endpoint in ['/api/register?compact=1','/api/collections','/api/register?deleted=1&compact=1']:
            started=time.perf_counter();result=self.admin.request(endpoint);measurements[endpoint]=round(time.perf_counter()-started,3)
            if endpoint.startswith('/api/register?compact'):
                self.assertEqual(len(result),10000);self.assertTrue(all(r['needs_classification'] for r in result));self.assertNotIn('columns',result[0])
            if endpoint=='/api/collections':self.assertEqual(result[0]['count'],10000)
        print('Fictional 10,000-document HTTP timings (seconds):',measurements,flush=True)
