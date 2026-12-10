"""Division retirement must preserve files, source values and private routing boundaries."""
import io
import sys
import tempfile
import unittest
from pathlib import Path
from openpyxl import Workbook
from desktop_runtime import HostService
from self_check import Client

class DivisionLifecycleTests(unittest.TestCase):
    def setUp(self):
        old=sys.modules.pop('app',None)
        def restore():
            sys.modules.pop('app',None)
            if old is not None:sys.modules['app']=old
        self.addCleanup(restore)
        temp=tempfile.TemporaryDirectory(prefix='ncsc-divisions-');self.addCleanup(temp.cleanup)
        self.service=HostService(Path(temp.name)/'data',port=0,address='127.0.0.1');self.service.start();self.addCleanup(self.service.stop)
        self.admin=Client(self.service.local_url)
        self.admin.request('/api/setup',{'username':'fixture.admin','name':'Fictional administrator','password':'fixture-password-123'})
        self.admin.csrf=self.admin.request('/api/me')['csrf']
        for username,division in [('fixture.ops','OPS'),('fixture.afs','AFS')]:
            self.admin.request('/api/users',{'username':username,'name':username,'department':division,'role':'staff','password':'fixture-password-123'})
        self.people={u['department']:u for u in self.admin.request('/api/users')}
    def division(self,code):return next(d for d in self.admin.request('/api/divisions') if d['code']==code)
    def change(self,code,action,**extra):
        d=self.division(code);return self.admin.request('/api/division-'+action,{'code':code,'version':d['version'],**extra})
    def row(self,rid):return self.admin.request('/api/record/'+rid)
    def new(self,groups):
        return self.admin.request('/api/new',{'cells':{'Subject':'Fictional original subject','Assigned to':' / '.join(g['division'] for g in groups)},'assignments':groups})['id']
    def client(self,username):
        client=Client(self.service.local_url);client.request('/api/login',{'username':username,'password':'fixture-password-123'});client.csrf=client.request('/api/me')['csrf'];return client
    def test_archive_quarantines_only_affected_groups_and_invalidates_sessions(self):
        ops=self.client('fixture.ops');afs=self.client('fixture.afs')
        rid=self.new([{'division':'OPS','user_ids':[self.people['OPS']['id']]},{'division':'AFS','user_ids':[]}])
        before=self.row(rid);self.change('OPS','archive');after=self.row(rid)
        self.assertEqual(after['cells'],before['cells']);self.assertEqual(after['register_key'],before['register_key'])
        self.assertTrue(after['needs_classification']);self.assertEqual(after['departments'],['AFS'])
        self.assertEqual(after['assignments'],[{'division':'AFS','user_ids':[]}]);self.assertEqual(after['pending_assignments'][0]['user_ids'],[self.people['OPS']['id']])
        self.assertGreater(after['routing_revision'],before['routing_revision']);ops.request('/api/register',expected=401)
        self.assertIn(rid,[r['id'] for r in afs.request('/api/register')]);self.assertNotIn('OPS',[d['code'] for d in self.admin.request('/api/departments')])
        # Ordinary field edits must not discard the held private recipient.
        self.admin.request('/api/save',{'id':rid,'version':after['version'],'cells':{**after['cells'],'Subject':'Fictional revised subject'}})
        self.assertEqual(self.row(rid)['pending_assignments'],after['pending_assignments'])
    def test_restore_restores_original_private_person_and_old_access_setting(self):
        rid=self.new([{'division':'OPS','user_ids':[self.people['OPS']['id']]}]);self.change('OPS','archive');self.change('OPS','restore')
        row=self.row(rid);self.assertFalse(row['needs_classification']);self.assertEqual(row['assigned_user_ids'],[self.people['OPS']['id']]);self.assertEqual(row['shared_divisions'],[])
        self.assertIn(rid,[r['id'] for r in self.client('fixture.ops').request('/api/register')])
    def test_permanent_delete_recreate_matches_shared_but_keeps_named_route_pending(self):
        shared=self.new([{'division':'OPS','user_ids':[]}]);private=self.new([{'division':'OPS','user_ids':[self.people['OPS']['id']]}])
        self.change('OPS','archive');self.change('OPS','purge',confirmation='OPS')
        self.service.backend.init();self.assertNotIn('OPS',[d['code'] for d in self.admin.request('/api/divisions')])
        self.admin.request('/api/departments',{'code':'OPS','name':'Operations'})
        self.assertEqual(self.row(shared)['shared_divisions'],['OPS']);self.assertFalse(self.row(shared)['needs_classification'])
        held=self.row(private);self.assertTrue(held['needs_classification']);self.assertEqual(held['assignments'],[])
        account=next(u for u in self.admin.request('/api/users') if u['id']==self.people['OPS']['id']);self.assertTrue(account['archived_at']);self.assertFalse(account['active'])
        self.admin.request('/api/account-restore',{'id':account['id']})
        self.admin.request('/api/account-update',{**account,'active':True})
        self.assertEqual(self.row(private)['assigned_user_ids'],[account['id']]);self.assertFalse(self.row(private)['pending_assignments'])
    def test_new_code_exact_name_match_and_ambiguous_names(self):
        rid=self.new([{'division':'OPS','user_ids':[]}]);self.change('OPS','archive');self.change('OPS','purge',confirmation='OPS')
        self.admin.request('/api/departments',{'code':'OPER','name':'Operations'})
        self.assertEqual(self.row(rid)['shared_divisions'],['OPER']);self.assertEqual(self.row(rid)['cells']['Assigned to'],'OPS')
    def test_ambiguous_matching_never_widens_a_private_assignment(self):
        rid=self.new([{'division':'OPS','user_ids':[self.people['OPS']['id']]}])
        self.change('OPS','archive')
        self.admin.request('/api/departments',{'code':'OTHER','name':'Operations'})
        self.change('OPS','restore')
        row=self.row(rid);self.assertTrue(row['needs_classification']);self.assertEqual(row['assignments'],[])
        self.assertEqual(row['pending_assignments'][0]['user_ids'],[self.people['OPS']['id']])
    def test_admin_version_confirmation_and_archive_first_guards(self):
        ops=self.client('fixture.ops');d=self.division('OPS')
        ops.request('/api/divisions',expected=403)
        ops.request('/api/division-archive',{'code':'OPS','version':d['version']},expected=403)
        self.admin.request('/api/division-purge',{'code':'OPS','version':d['version'],'confirmation':'OPS'},expected=400)
        self.admin.request('/api/division-archive',{'code':'ORD','version':self.division('ORD')['version']},expected=400)
        self.change('OPS','archive')
        self.admin.request('/api/division-restore',{'code':'OPS','version':d['version']},expected=409)
        self.admin.request('/api/division-purge',{'code':'OPS','version':self.division('OPS')['version'],'confirmation':'WRONG'},expected=400)
        self.assertTrue(self.division('OPS')['archived_at'])
    def test_original_excel_attachment_bytes_and_native_layout_preview(self):
        rid=self.new([{'division':'OPS','user_ids':[]}]);workbook=Workbook();sheet=workbook.active;sheet.merge_cells('A1:D1');sheet['A1']='Fictional official header';sheet['A3']='Original subject';sheet.column_dimensions['A'].width=45
        buffer=io.BytesIO();workbook.save(buffer);original=buffer.getvalue()
        self.admin.request('/api/attach',{'record':rid,'version':self.row(rid)['version'],'kind':'MOV','slot':'1'},upload=('Fictional.xlsx',original))
        attachment=self.row(rid)['files'][0];self.assertEqual(self.admin.request('/api/file/'+attachment['id']),original)
        if self.service.backend.office_converter():
            rendered=self.admin.request('/api/file-preview/'+attachment['id']);self.assertTrue(rendered.startswith(b'%PDF'))
            self.assertEqual(rendered,self.admin.request('/api/file-preview/'+attachment['id']))
        self.change('OPS','archive');self.assertEqual(self.admin.request('/api/file/'+attachment['id']),original)
