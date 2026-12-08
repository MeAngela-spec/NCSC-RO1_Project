"""Experiment register contracts: source fidelity, monthly sequence, no seeded documents."""
import io
import tempfile
import sys
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from openpyxl import Workbook, load_workbook
from desktop_runtime import HostService
from self_check import Client
from register_catalog import CATALOG, definition

class RegisterCatalogTests(unittest.TestCase):
    def setUp(self):
        previous=sys.modules.pop('app',None)
        def restore_module():
            sys.modules.pop('app',None)
            if previous is not None:sys.modules['app']=previous
        self.addCleanup(restore_module)
        self.tmp=tempfile.TemporaryDirectory(prefix='ncsc-register-test-')
        self.service=HostService(Path(self.tmp.name)/'data',port=0,address='127.0.0.1');self.service.start()
        self.admin=Client(self.service.local_url)
        self.admin.request('/api/setup',{'username':'fixture.registry','name':'Fictional registry officer','password':'fixture-password-123'})
        self.admin.csrf=self.admin.request('/api/me')['csrf']
    def tearDown(self):
        self.service.stop();self.tmp.cleanup()
    def test_empty_workspace_and_complete_catalog(self):
        catalog=self.admin.request('/api/register-catalog')
        self.assertEqual(len(catalog),23)
        self.assertEqual([t['name'] for t in catalog if t['kind']=='internal'],['INCOMING_OUTGOING','TRAVEL ORDER'])
        self.assertEqual(len([t for t in catalog if t['kind']=='external']),21)
        self.assertEqual(self.admin.request('/api/register'),[])
        self.assertEqual(self.admin.request('/api/collections'),[])
        self.service.backend.init()
        self.assertEqual(self.admin.request('/api/register'),[])
    def test_source_sheets_and_blanks_survive_import_edit_export(self):
        workbook=Workbook();workbook.remove(workbook.active)
        for item in CATALOG[:2]:
            sheet=workbook.create_sheet(item['name']);sheet.append(['INCOMING / OUTGOING DOCUMENTS']);sheet.append(item['columns'])
        s=workbook['INCOMING_OUTGOING']
        s.append(['1','2026-01-05','AFS','Fictional DTR','SIGNATURE / INITIAL','ORD','','✅ Completed','DTR'])
        s.cell(2,11,'Summary');s.cell(4,11,'Status Summary');s.cell(100,1,99)
        t=workbook['TRAVEL ORDER'];t.append(['','2026-08-03','ORD','TRAVEL ORDER NO. 2026-08-09','Fictional personnel','August 4-7','','','','',''])
        raw=io.BytesIO();workbook.save(raw)
        preview=self.admin.request('/api/preview',{},upload=('Fictional.xlsx',raw.getvalue()))
        self.assertEqual([len(d['rows']) for d in preview['datasets']],[1,1])
        result=self.admin.request('/api/import',{'token':preview['token'],'datasets':[{'index':i,'mappings':d['mappings']} for i,d in enumerate(preview['datasets'])]})
        records=self.admin.request('/api/register');self.assertEqual(len(records),2)
        internal=next(r for r in records if r['register_key']=='internal-1')
        self.assertEqual(internal['columns'],CATALOG[0]['columns'])
        self.assertNotIn('Ref. No.',internal['cells']);self.assertEqual(internal['cells']['Status'],'✅ Completed')
        original=internal['cells'].copy()
        self.admin.request('/api/save',{'id':internal['id'],'version':internal['version'],'cells':original})
        row=self.admin.request('/api/record/'+internal['id']);self.assertEqual(row['cells'],original)
        self.admin.request('/api/columns',{'id':internal['collection_id'],'add':['Unrequested field'],'mappings':internal['mappings']},expected=400)
        self.admin.request('/api/new',{'collection':internal['collection_id'],'cells':{'SUBJECT':'Wrong create path'}},expected=400)
        from matrix_print import matrix_html
        html=matrix_html([row])
        self.assertIn('DATE RELEASED',html);self.assertNotIn('<th>Hard Copy Routed</th>',html)
        export=self.admin.request('/api/export',{'ids':[internal['id']],'format':'xlsx'})
        sheet=load_workbook(io.BytesIO(export)).active
        self.assertEqual([c.value for c in sheet[8]],CATALOG[0]['columns'])
        self.assertEqual(sheet.cell(9,8).value,'✅ Completed')
        travel=next(r for r in records if r['is_travel']);self.assertEqual(travel['travel_month'],'2026-08')
        new=self.admin.request('/api/new',{'register_key':'internal-2','travel_month':'2026-08','cells':{}})
        row=self.admin.request('/api/record/'+new['id']);self.assertEqual(row['cells']['SUBJECT'],'TRAVEL ORDER NO. 2026-08-10')
        self.assertEqual(row['cells']['Status'],'');self.assertNotIn('Action Taken',row['cells'])
        self.assertEqual(len(result['collections']),2)
    def test_monthly_numbers_are_atomic_and_reset_without_filling_other_fields(self):
        def create():
            return self.admin.request('/api/new',{'register_key':'internal-2','travel_month':'2026-09','cells':{}})['id']
        with ThreadPoolExecutor(max_workers=2) as pool:ids=list(pool.map(lambda _:create(),range(2)))
        rows=[self.admin.request('/api/record/'+rid) for rid in ids]
        self.assertEqual({r['cells']['SUBJECT'] for r in rows},{'TRAVEL ORDER NO. 2026-09-01','TRAVEL ORDER NO. 2026-09-02'})
        new=self.admin.request('/api/new',{'register_key':'internal-2','travel_month':'2026-10','cells':{}})['id']
        october=self.admin.request('/api/record/'+new);self.assertEqual(october['cells']['SUBJECT'],'TRAVEL ORDER NO. 2026-10-01')
        sheet=load_workbook(io.BytesIO(self.admin.request('/api/export',{'ids':ids+[new],'format':'xlsx'}))).active
        labels=[r[0].value for r in sheet if r[0].value]
        self.assertIn('September 2026',labels);self.assertIn('October 2026',labels)
        self.assertEqual(october['cells']['DATE RECEIVED'],'')
        self.admin.request('/api/new',{'register_key':'internal-2','travel_month':'2026-13','cells':{}},expected=400)
        self.assertEqual(len(self.admin.request('/api/register')),3)
    def test_external_preserves_distinct_action_fields_and_empty_worksheets(self):
        item=definition('external-3');book=Workbook();sheet=book.active;sheet.title=item['name'];sheet.append(item['columns'])
        sheet.append(['1','2026-01-05','ORIGINAL-0001','Fictional memo','OPS','','Requested note','AFS action','OPS action','',''])
        empty=book.create_sheet('OUTGOING 2026');empty.append(definition('external-20')['columns']);empty.cell(30,3,'PREFILLED-REFERENCE')
        raw=io.BytesIO();book.save(raw)
        preview=self.admin.request('/api/preview',{},upload=('Fictional-external.xlsx',raw.getvalue()))
        self.assertEqual([len(d['rows']) for d in preview['datasets']],[1,0])
        self.admin.request('/api/import',{'token':preview['token'],'datasets':[{'index':i,'mappings':d['mappings']} for i,d in enumerate(preview['datasets'])]})
        row=self.admin.request('/api/register')[0]
        self.assertEqual(row['register_kind'],'external');self.assertEqual(row['cells']['Action Taken (AFS)'],'AFS action');self.assertEqual(row['cells']['Action Taken (OPS)'],'OPS action')
        self.assertEqual(row['cells']['Column 7'],'Requested note');self.assertEqual(row['cells']['Status'],'')
        self.assertEqual(len(self.admin.request('/api/collections')),2)
        self.admin.request('/api/users',{'username':'fixture.viewer','name':'Fictional viewer','department':'AFS','role':'viewer','password':'fixture-password-123'})
        other=Client(self.service.local_url);other.request('/api/login',{'username':'fixture.viewer','password':'fixture-password-123'});other.csrf=other.request('/api/me')['csrf']
        other.request('/api/record/'+row['id'],expected=403)
        other.request('/api/new',{'register_key':'internal-1','cells':{'SUBJECT':'Unauthorized'}},expected=403)
