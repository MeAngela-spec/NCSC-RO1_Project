"""Destination binding, direction metadata and chronological dates with original cells retained."""
import io
import sys
import tempfile
import unittest
from pathlib import Path
from openpyxl import Workbook
from desktop_runtime import HostService
from self_check import Client
from register_catalog import definition

class DestinationTests(unittest.TestCase):
    def setUp(self):
        old=sys.modules.pop('app',None)
        def restore():
            sys.modules.pop('app',None)
            if old is not None:sys.modules['app']=old
        self.addCleanup(restore)
        self.tmp=tempfile.TemporaryDirectory(prefix='ncsc-scope-tests-');self.addCleanup(self.tmp.cleanup)
        self.service=HostService(Path(self.tmp.name)/'data',port=0,address='127.0.0.1');self.service.start();self.addCleanup(self.service.stop)
        self.admin=Client(self.service.local_url)
        self.admin.request('/api/setup',{'username':'fixture.scope','name':'Fictional records officer','password':'fixture-password-123'});self.admin.csrf=self.admin.request('/api/me')['csrf']
    def workbook(self,key):
        item=definition(key);w=Workbook();s=w.active;s.title=item['name'];s.append(item['columns'])
        row=['']*len(item['columns']);row[next(i for i,h in enumerate(item['columns']) if h.upper()=='SUBJECT')]='Fictional correspondence';s.append(row)
        raw=io.BytesIO();w.save(raw);return raw.getvalue()
    def imported(self,preview):
        return self.admin.request('/api/import',{'token':preview['token'],'datasets':[{'index':i,'mappings':d['mappings']} for i,d in enumerate(preview['datasets'])]})
    def test_generic_internal_preview_remains_internal_through_confirmation(self):
        preview=self.admin.request('/api/preview',{'target_kind':'internal','target_key':'internal-1','target_direction':'incoming'},upload=('File.csv',b'DATE RECEIVED,FROM,SUBJECT,FORWARDED TO,Status\n2026-01-05,AFS,Fictional record,OPS,\n'))
        d=preview['datasets'][0];self.assertEqual(d['register_key'],'internal-1');self.assertEqual(d['internal_direction'],'incoming')
        self.assertEqual(d['columns'],['DATE RECEIVED','FROM','SUBJECT','FORWARDED TO','Status'])
        # A modified confirmation payload cannot change the server-owned preview destination.
        self.admin.request('/api/import',{'token':preview['token'],'target_kind':'external','datasets':[{'index':0,'mappings':d['mappings']}]})
        row=self.admin.request('/api/register')[0]
        self.assertEqual((row['register_kind'],row['internal_direction']),('internal','incoming'))
        self.assertEqual(row['cells']['Status'],'');self.assertNotIn('Ref. No.',row['cells'])
        self.assertEqual(self.imported(preview)['collections'],[row['collection_id']])
        # A new source-template document must not inherit a shorter imported layout.
        new=self.admin.request('/api/new',{'register_key':'internal-1','collection':row['collection_id'],'internal_direction':'incoming','cells':{'SUBJECT':'Fictional full layout','TYPE':'Memo','DATE RELEASED':'2026-01-06'}})
        manual=self.admin.request('/api/record/'+new['id'])
        self.assertNotEqual(manual['collection_id'],row['collection_id'])
        self.assertEqual(manual['cells']['TYPE'],'Memo');self.assertIn('TYPE',manual['columns'])
    def test_targeted_generic_import_keeps_adaptive_aliases_and_original_headings(self):
        p=self.admin.request('/api/preview',{'target_kind':'internal','target_key':'internal-1','target_direction':'incoming'},
            upload=('Other headings.csv',b'Document title,Date received,Assigned division,Document status\nFictional alias record,2026-01-05,OPS,Pending\n'))
        self.imported(p);row=self.admin.request('/api/register')[0]
        self.assertEqual(row['columns'],['Document title','Date received','Assigned division','Document status'])
        self.assertEqual(row['mappings']['subject'],'Document title')
        self.assertEqual(row['mappings']['assigned'],'Assigned division')
        self.assertEqual(row['routed_date'],'2026-01-05');self.assertEqual(row['departments'],['OPS'])
        self.assertEqual(row['cells']['Document status'],'Pending');self.assertNotIn('Subject',row['cells'])
    def test_mismatched_known_workbook_is_rejected_without_partial_import(self):
        for key,kind,target in [('external-3','internal','internal-1'),('internal-1','external','external-3')]:
            self.admin.request('/api/preview',{'target_kind':kind,'target_key':target},upload=('Wrong.xlsx',self.workbook(key)),expected=400)
        self.assertEqual(self.admin.request('/api/register'),[])
        self.assertEqual(self.admin.request('/api/collections'),[])
        self.admin.request('/api/preview',{'target_kind':'auto'},upload=('Unknown.csv',b'Subject\nFictional\n'),expected=400)
        self.admin.request('/api/preview',{'target_kind':'internal','target_key':'external-3'},upload=('Unknown.csv',b'Subject\nFictional\n'),expected=400)
    def test_external_destination_and_travel_direction_validation(self):
        p=self.admin.request('/api/preview',{'target_kind':'external','target_key':'external-3'},upload=('Other.csv',b'Subject,Assigned to\nFictional,OPS\n'));self.imported(p)
        row=self.admin.request('/api/register')[0];self.assertEqual(row['register_kind'],'external')
        self.admin.request('/api/new',{'register_key':'internal-2','internal_direction':'outgoing','cells':{'SUBJECT':'Wrong direction'}},expected=400)
    def test_classification_repairs_legacy_records_without_rewriting_source_cells(self):
        p=self.admin.request('/api/preview',{},upload=('Legacy.csv',b'Subject,Assigned to\nFictional legacy,OPS\n'));self.imported(p)
        original=self.admin.request('/api/register')[0]
        self.admin.request('/api/classify-records',{'items':[{'id':original['id'],'version':original['version']}],'register_key':'internal-1','internal_direction':'outgoing'})
        row=self.admin.request('/api/record/'+original['id'])
        self.assertEqual(row['cells'],original['cells']);self.assertEqual(row['register_kind'],'internal');self.assertEqual(row['internal_direction'],'outgoing')
        self.assertTrue(any('classification' in e['message'] for e in row['events']))
        self.admin.request('/api/classify-records',{'items':[{'id':row['id'],'version':original['version']}],'register_key':'external-3'},expected=409)
        self.assertEqual(self.admin.request('/api/record/'+row['id'])['register_kind'],'internal')
        self.admin.request('/api/users',{'username':'fixture.ops','name':'Fictional OPS personnel','department':'OPS','role':'staff','password':'fixture-password-123'})
        staff=Client(self.service.local_url);staff.request('/api/login',{'username':'fixture.ops','password':'fixture-password-123'});staff.csrf=staff.request('/api/me')['csrf']
        staff.request('/api/classify-records',{'items':[{'id':row['id'],'version':row['version']}],'register_key':'external-3'},expected=403)
    def test_existing_combined_records_remain_unclassified_and_dates_are_oldest_first(self):
        for value in ['December 10, 2026','2026-01-05','02/03/2026']:
            self.admin.request('/api/new',{'register_key':'internal-1','cells':{'SUBJECT':'Fictional '+value,'DATE RECEIVED':value,'DATE RELEASED':'2026-12-31','FORWARDED TO':'OPS'}})
        rows=self.admin.request('/api/register')
        self.assertEqual([r['routed_date'] for r in rows],['2026-01-05','2026-02-03','2026-12-10'])
        self.assertTrue(all(not r['internal_direction'] for r in rows))
        self.assertEqual(rows[0]['date_values']['DATE RELEASED'],'2026-12-31')
        self.service.backend.init()
        self.assertTrue(all(not r['internal_direction'] for r in self.admin.request('/api/register')))
    def test_reclassified_legacy_travel_numbers_are_included_in_monthly_sequence(self):
        p=self.admin.request('/api/preview',{},upload=('Legacy travel.csv',b'Subject,Assigned to\nTRAVEL ORDER NO. 2026-01-07,OPS\n'));self.imported(p)
        row=self.admin.request('/api/register')[0]
        self.admin.request('/api/classify-records',{'items':[{'id':row['id'],'version':row['version']}],'register_key':'internal-2'})
        created=self.admin.request('/api/new',{'register_key':'internal-2','travel_month':'2026-01','cells':{}})
        new=self.admin.request('/api/record/'+created['id'])
        self.assertEqual(new['cells']['SUBJECT'],'TRAVEL ORDER NO. 2026-01-08')
        self.assertEqual(self.admin.request('/api/record/'+row['id'])['cells'],row['cells'])
    def test_original_mov_headings_keep_complete_links_and_export_values(self):
        url='https://mail.google.com/mail/u/0/#inbox/'+'fictional-id-'*12
        raw=('Subject,MOVS,REPLIED/MOVS\nFictional evidence,'+url+','+url+'\n').encode()
        preview=self.admin.request('/api/preview',{'target_kind':'external','target_key':'external-3'},upload=('Fictional MOVs.csv',raw))
        self.imported(preview);row=self.admin.request('/api/register')[0]
        for column in ('MOVS','REPLIED/MOVS'):
            self.assertEqual(row['cells'][column],url)
            self.assertEqual(row['movs'][column][0],{'name':url,'url':url,'type':'link'})
            self.assertEqual(self.service.backend.export_value(row,column),url)
    def test_new_directions_and_classification_batch_are_atomic(self):
        ids=[]
        for direction in ('incoming','outgoing'):
            ids.append(self.admin.request('/api/new',{'register_key':'internal-1','internal_direction':direction,'cells':{'SUBJECT':'Fictional '+direction}})['id'])
        rows=[self.admin.request('/api/record/'+rid) for rid in ids]
        self.assertEqual([r['internal_direction'] for r in rows],['incoming','outgoing'])
        self.admin.request('/api/classify-records',{'register_key':'external-3','items':[{'id':rows[0]['id'],'version':rows[0]['version']},{'id':rows[1]['id'],'version':0}]},expected=409)
        self.assertTrue(all(self.admin.request('/api/record/'+rid)['register_kind']=='internal' for rid in ids))
