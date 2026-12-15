"""Real HTTP checks for department assignment and recoverable batch operations."""
import io
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from desktop_runtime import HostService
from self_check import Client


class DepartmentAndBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="ncsc-workflow-tests-")
        cls.service = HostService(Path(cls.temporary.name) / "data", port=0, address="127.0.0.1")
        cls.service.start()
        cls.app = cls.service.backend
        cls.admin = Client(cls.service.local_url)
        cls.admin.request("/api/setup", {"username":"fixture.admin", "name":"Fictional administrator", "password":"fixture-password-123"})
        cls.admin.csrf = cls.admin.request("/api/me")["csrf"]
        for username, department, role in [("fixture.ops","OPS","staff"), ("fixture.afs","AFS","staff"), ("fixture.records","ORD","records"), ("fixture.review","OPS","viewer")]:
            cls.admin.request("/api/users", {"username":username,"name":username,"department":department,"role":role,"password":"fixture-password-123"})
        cls.users = {row["username"]:row for row in cls.admin.request("/api/users")}

    @classmethod
    def tearDownClass(cls):
        cls.service.stop()
        cls.temporary.cleanup()

    def client(self, username):
        client = Client(self.service.local_url)
        client.request("/api/login", {"username":username,"password":"fixture-password-123"})
        client.csrf = client.request("/api/me")["csrf"]
        return client

    def record(self, rid):
        return self.admin.request("/api/record/" + rid)

    def items(self, ids):
        return [{"id":rid,"version":self.record(rid)["version"]} for rid in ids]

    def test_routed_date_metadata_and_registration_fallback(self):
        for original in ["2024-12-01", "12/01/2024", "December 1, 2024", "1 Dec 2024"]:
            with self.subTest(original=original):
                rid = self.admin.request("/api/new", {"cells":{
                    "Subject":"Fictional dated correspondence", "Assigned to":"OPS",
                    "Hard Copy Routed":original}})["id"]
                row = self.record(rid)
                self.assertEqual(row["routed_date"], "2024-12-01")
                self.assertEqual(row["cells"]["Hard Copy Routed"], original)
                # The reference-year filter and source date have independent meanings.
                self.assertEqual(row["year"], str(datetime.now().year))
                visible = self.client("fixture.ops").request("/api/register")
                self.assertEqual(next(r for r in visible if r["id"] == rid)["routed_date"], "2024-12-01")
        rid = self.admin.request("/api/new", {"cells":{
            "Subject":"Fictional undated correspondence", "Assigned to":"OPS"}})["id"]
        row = self.record(rid)
        self.assertEqual(row["routed_date"], row["created"][:10])
        rid = self.admin.request("/api/new", {"cells":{
            "Subject":"Fictional ambiguous date", "Assigned to":"OPS",
            "Hard Copy Routed":"Awaiting confirmation"}})["id"]
        self.assertEqual(self.record(rid)["routed_date"], "")

    def test_department_staff_membership_status_and_history(self):
        ops = self.users["fixture.ops"]["id"]
        afs = self.users["fixture.afs"]["id"]
        before = len(self.admin.request("/api/register"))
        self.admin.request("/api/new", {"cells":{"Subject":"Invalid staff assignment","Assigned to":"OPS"},"assigned_user_id":afs}, expected=400)
        self.assertEqual(len(self.admin.request("/api/register")), before)
        rid = self.admin.request("/api/new", {"cells":{"Subject":"Fictional coordination","Assigned to":"OPS"},"assigned_user_id":ops})["id"]
        row = self.record(rid)
        self.assertEqual(row["departments"], ["OPS"])
        self.assertEqual(row["assigned_staff"]["id"], ops)
        self.assertEqual(row["cells"]["Status"], "For routing")
        staff = self.client("fixture.ops")
        self.assertEqual([d["code"] for d in staff.request("/api/departments")], ["OPS"])
        self.client("fixture.afs").request("/api/record/"+rid, expected=403)
        for status in ["Received","Pending","Ongoing","Completed","For Comment","For Signature","Awaiting legal review"]:
            row = self.record(rid)
            staff.request("/api/save", {"id":rid,"version":row["version"],"cells":{**row["cells"],"Status":status,"Assigned to":"AFS"},"assigned_user_id":afs})
            row = self.record(rid)
            self.assertEqual(row["cells"]["Status"], status)
            self.assertEqual(row["assigned_user_id"], ops)
            self.assertEqual(row["cells"]["Assigned to"], "OPS")
        self.admin.request("/api/save", {"id":rid,"version":row["version"],"cells":{**row["cells"],"Assigned to":"AFS"},"assigned_user_id":ops}, expected=400)
        self.assertEqual(self.record(rid)["version"], row["version"])
        self.admin.request("/api/save", {"id":rid,"version":row["version"],"cells":{**row["cells"],"Assigned to":"AFS"}})
        self.assertIsNone(self.record(rid)["assigned_user_id"])
        self.assertTrue(any("Assigned staff" in event["message"] for event in self.record(rid)["events"]))
        directory = self.admin.request("/api/directory")
        self.assertNotIn(self.users["fixture.review"]["id"], [u["id"] for u in directory])
        shared = self.admin.request("/api/new", {"cells":{"Subject":"Fictional joint assignment","Assigned to":"AFS / OPS"}})["id"]
        self.assertEqual(self.record(shared)["departments"], ["AFS","OPS"])
        staff.request("/api/record/"+shared)
        self.client("fixture.afs").request("/api/record/"+shared)

    def test_memo_reference_sequence_collision_and_legacy_retention(self):
        year = datetime.now().year
        with self.app.connect() as connection:
            connection.execute("INSERT OR REPLACE INTO reference_sequence VALUES(?,987654)", (year,))
            prior = connection.execute("SELECT last FROM memo_reference_sequence WHERE year=?", (year,)).fetchone()
            collision = (prior["last"] if prior else 0) + 1
        imported_reference = f"RO1-MEMO-{year}-{collision:05d}"
        legacy_reference = f"RO1-{year}-000001"
        csv = ("Subject,Ref. No.,Assigned to\nFictional imported memo,"+imported_reference+",ORD\nFictional legacy record,"+legacy_reference+",OPS\n").encode()
        preview = self.admin.request("/api/preview", {}, upload=("Fictional-reference-matrix.csv",csv))
        imported = self.admin.request("/api/import", {"token":preview["token"],"datasets":[{"index":0,"mappings":preview["datasets"][0]["mappings"]}]})
        def register(index):
            client = self.client("fixture.admin")
            rid = client.request("/api/new", {"cells":{"Subject":"Fictional concurrent memo "+str(index)}})["id"]
            return client.request("/api/record/"+rid)["cells"]["Ref. No."]
        with ThreadPoolExecutor(max_workers=4) as pool:
            references = list(pool.map(register, range(4)))
        self.assertEqual(set(references), {f"RO1-MEMO-{year}-{collision+offset:05d}" for offset in range(1,5)})
        self.app.init()
        retained = [r["cells"]["Ref. No."] for r in self.admin.request("/api/register") if r["collection_id"] in imported["collections"]]
        self.assertEqual(set(retained), {imported_reference,legacy_reference})
        with patch.object(self.app,"datetime") as clock:
            clock.now.return_value = datetime(2042,1,2,9,0)
            rid = self.admin.request("/api/new", {"cells":{"Subject":"Fictional new-year memo"}})["id"]
            self.assertEqual(self.record(rid)["cells"]["Ref. No."], "RO1-MEMO-2042-00001")
        before = len(self.admin.request("/api/register"))
        with self.app.connect() as connection:
            connection.execute("INSERT OR REPLACE INTO memo_reference_sequence VALUES(2043,99999)")
            collections_before = connection.execute("SELECT COUNT(*) FROM collections").fetchone()[0]
        with patch.object(self.app,"datetime") as clock:
            clock.now.return_value = datetime(2043,1,2,9,0)
            self.admin.request("/api/new", {"cells":{"Subject":"Fictional exhausted sequence"}}, expected=400)
        self.assertEqual(len(self.admin.request("/api/register")), before)
        with self.app.connect() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM collections").fetchone()[0], collections_before)
            self.assertEqual(connection.execute("SELECT last FROM memo_reference_sequence WHERE year=2043").fetchone()[0], 99999)

    def test_password_change_verifies_rotates_code_and_ends_other_sessions(self):
        created = self.admin.request("/api/users", {"username":"fixture.password","name":"Fictional password test","department":"OPS","role":"staff","password":"fixture-password-123"})
        saved_code = created["recovery_code"]
        client = self.client("fixture.password")
        other = self.client("fixture.password")
        new_password = "new-fixture-password-456"
        body = {"current":"fixture-password-123","password":new_password,"confirmation":new_password}
        client.request("/api/password", body, expected=400)
        client.request("/api/password", {**body,"code":"wrong-code"}, expected=400)
        client.request("/api/password", {**body,"code":saved_code,"confirmation":"does-not-match"}, expected=400)
        client.request("/api/password", {**body,"code":saved_code,"current":"wrong-current-password"}, expected=400)
        self.assertIsNotNone(other.request("/api/me")["user"])
        result = client.request("/api/password", {**body,"code":saved_code.lower()})
        self.assertNotEqual(result["recovery_code"], saved_code)
        self.assertIsNotNone(client.request("/api/me")["user"])
        self.assertIsNone(other.request("/api/me")["user"])
        client.request("/api/password", {**body,"current":new_password,"code":saved_code}, expected=400)
        Client(self.service.local_url).request("/api/login", {"username":"fixture.password","password":"fixture-password-123"}, expected=401)
        new_session = Client(self.service.local_url)
        new_session.request("/api/login", {"username":"fixture.password","password":new_password})
        client.request("/api/recover", {"username":"fixture.password","code":saved_code,"password":"reset-fixture-password"}, expected=400)
        reset = client.request("/api/recover", {"username":"fixture.password","code":result["recovery_code"],"password":"reset-fixture-password"})
        self.assertNotEqual(reset["recovery_code"], result["recovery_code"])
        self.assertIsNone(client.request("/api/me")["user"])
        Client(self.service.local_url).request("/api/login", {"username":"fixture.password","password":"reset-fixture-password"})

    def test_import_bulk_restore_and_purge_preserve_shared_files(self):
        import openpyxl
        workbook = openpyxl.Workbook()
        first = workbook.active
        first.title = "Routing"
        first.append(["Subject","Assigned to","Status"])
        first.append(["Fictional document A","OPS","Pending"])
        first.append(["Fictional document B","AFS","Ongoing"])
        second = workbook.create_sheet("Follow-up")
        second.append(["Subject","Assigned to","Status"])
        second.append(["Fictional document C","OPS","Received"])
        output = io.BytesIO()
        workbook.save(output)
        workbook.close()
        original = output.getvalue()
        preview = self.admin.request("/api/preview", {}, upload=("Fictional-workbook.xlsx", original))
        imported = self.admin.request("/api/import", {"token":preview["token"],"datasets":[{"index":i,"mappings":d["mappings"]} for i,d in enumerate(preview["datasets"])]})
        cids = imported["collections"]
        ids = [r["id"] for r in self.admin.request("/api/register") if r["collection_id"] in cids]
        self.assertEqual(len(ids), 3)
        collections = [c for c in self.admin.request("/api/collections") if c["id"] in cids]
        selection = [{"id":c["id"],"revision":c["revision"]} for c in collections]
        self.admin.request("/api/archive-collections", {"items":[selection[0],{**selection[1],"revision":"stale"}]}, expected=409)
        self.assertTrue(all(not self.record(rid)["deleted_at"] for rid in ids))
        first_row = self.record(ids[0])
        evidence = b"Fictional supporting evidence"
        self.admin.request("/api/attach", {"record":ids[0],"version":first_row["version"],"kind":"MOV","slot":1}, upload=("Evidence.txt",evidence))
        selection = [{"id":c["id"],"revision":c["revision"]} for c in self.admin.request("/api/collections") if c["id"] in cids]
        self.assertEqual(self.admin.request("/api/archive-collections", {"items":selection})["count"], 3)
        items = self.items(ids)
        self.admin.request("/api/restore-batch", {"items":[items[0],{**items[1],"version":0}]}, expected=400)
        self.assertTrue(all(self.record(rid)["deleted_at"] for rid in ids))
        self.assertEqual(self.admin.request("/api/restore-batch", {"items":items})["count"], 3)
        row = self.record(ids[0])
        file_id = next(f["id"] for f in row["files"] if f["name"] == "Evidence.txt")
        self.assertEqual(self.admin.request("/api/file/"+file_id), evidence)
        self.admin.request("/api/archive-batch", {"items":self.items(ids)})
        lone = next(rid for rid in ids if sum(self.record(other)["collection_id"]==self.record(rid)["collection_id"] for other in ids)==1)
        self.admin.request("/api/purge-batch", {"items":self.items([lone]),"confirmation":"DELETE 1"})
        with self.app.connect() as connection:
            source = connection.execute("SELECT path FROM files WHERE kind='Original import' AND collection_id IN (?,?)", cids).fetchone()["path"]
        self.assertEqual((self.app.FILES/source).read_bytes(), original)
        remaining = [rid for rid in ids if rid != lone]
        items = self.items(remaining)
        self.admin.request("/api/purge-batch", {"items":[items[0],{**items[1],"version":0}],"confirmation":"DELETE 2"}, expected=400)
        self.admin.request("/api/purge-batch", {"items":items,"confirmation":"wrong"}, expected=400)
        self.assertTrue(all(self.record(rid)["deleted_at"] for rid in remaining))
        result = self.admin.request("/api/purge-batch", {"items":items,"confirmation":"DELETE 2"})
        self.assertEqual(result["count"], 2)
        self.assertFalse(result["cleanup_pending"])
        self.assertFalse((self.app.FILES/source).exists())
        self.assertFalse((self.app.FILES/file_id).exists())

    def test_bulk_permissions_and_duplicate_selection(self):
        rid = self.admin.request("/api/new", {"cells":{"Subject":"Fictional restricted deletion","Assigned to":"OPS"}})["id"]
        items = self.items([rid])
        self.client("fixture.ops").request("/api/archive-collections", {"items":[]}, expected=403)
        self.client("fixture.review").request("/api/restore-batch", {"items":items}, expected=403)
        self.admin.request("/api/archive-batch", {"items":items})
        items = self.items([rid])
        self.client("fixture.records").request("/api/purge-batch", {"items":items,"confirmation":"DELETE 1"}, expected=403)
        self.admin.request("/api/restore-batch", {"items":items+items}, expected=400)
        self.assertTrue(self.record(rid)["deleted_at"])
        self.client("fixture.records").request("/api/restore-batch", {"items":items})
        self.assertIsNone(self.record(rid)["deleted_at"])

    def test_private_access_and_per_person_acknowledgement(self):
        self.admin.request("/api/users", {"username":"fixture.peer","name":"Fictional OPS peer","department":"OPS","role":"staff","password":"fixture-password-123"})
        self.admin.request("/api/users", {"username":"fixture.ord","name":"Fictional ORD officer","department":"ORD","role":"staff","password":"fixture-password-123"})
        peer = self.client("fixture.peer")
        owner = self.client("fixture.ops")
        reviewer = self.client("fixture.review")
        private = self.admin.request("/api/new", {"cells":{"Subject":"Fictional private memo","Assigned to":"OPS","Status":"For Comment"},"assigned_user_id":self.users["fixture.ops"]["id"]})["id"]
        collection = self.record(private)["collection_id"]
        shared = self.admin.request("/api/new", {"collection":collection,"cells":{"Subject":"Fictional shared memo","Assigned to":"OPS","Status":"Pending"}})["id"]
        before = self.record(private)
        self.admin.request("/api/attach", {"record":private,"kind":"MOV","slot":1,"version":before["version"]}, upload=("Private-evidence.txt",b"fictional private evidence"))
        row = self.record(private)
        fid = row["files"][0]["id"]
        for denied in [peer,reviewer,self.client("fixture.afs")]:
            denied.request("/api/record/"+private,expected=403)
            denied.request("/api/file/"+fid,expected=403)
            denied.request("/api/file-preview/"+fid,expected=403)
            denied.request("/api/docx/"+private,expected=403)
            denied.request("/api/print/"+private,expected=403)
            denied.request("/api/export",{"ids":[private],"format":"xlsx"},expected=403)
            denied.request("/api/print-job",{"ids":[private]},expected=403)
            denied.request("/api/slip-draft",{"ids":[private,shared]},expected=403)
            denied.request("/api/acknowledge",{"id":private,"version":row["version"]},expected=403)
        for allowed in [owner,self.admin,self.client("fixture.records"),self.client("fixture.ord")]:
            allowed.request("/api/record/"+private)
        self.assertNotIn(private,[r["id"] for r in peer.request("/api/register")])
        self.assertEqual([r["id"] for r in peer.request("/api/records?collection="+collection)],[shared])
        self.assertEqual(next(c for c in peer.request("/api/collections") if c["id"]==collection)["count"],1)
        self.assertTrue(owner.request("/api/record/"+private)["is_new"])
        # Reading or updating status is not acknowledgement.
        self.assertTrue(owner.request("/api/record/"+private)["is_new"])
        owner.request("/api/acknowledge",{"id":private,"version":row["version"]})
        self.assertFalse(owner.request("/api/record/"+private)["is_new"])
        self.assertEqual(self.record(private)["cells"]["Status"],"For Comment")
        shared_row = self.record(shared)
        owner.request("/api/acknowledge",{"id":shared,"version":shared_row["version"]})
        self.assertFalse(owner.request("/api/record/"+shared)["is_new"])
        self.assertFalse(peer.request("/api/record/"+shared)["is_new"])
        self.admin.request("/api/save",{"id":private,"version":row["version"],"cells":row["cells"],"assigned_user_id":next(u["id"] for u in self.admin.request('/api/users') if u['username']=='fixture.peer')})
        owner.request("/api/record/"+private,expected=403)
        self.assertTrue(peer.request("/api/record/"+private)["is_new"])
        # A cached native-print page must also stop being accessible after rerouting.
        import print_jobs
        import pypdfium2
        document = pypdfium2.PdfDocument.new()
        page = document.new_page(100,100);page.close()
        raw = io.BytesIO();document.save(raw);document.close()
        job = print_jobs.create(raw.getvalue(),self.users["fixture.ops"]["id"],[private])
        owner.request(job["pages"][0]["url"],expected=403)

    def test_departments_and_permanent_account_removal_keep_private_identity(self):
        self.client("fixture.ops").request("/api/departments",{"code":"PLAN","name":"Planning"},expected=403)
        self.admin.request("/api/departments",{"code":"PLN","name":"Planning Section"})
        self.admin.request("/api/departments",{"code":"pln","name":"Duplicate"},expected=400)
        created = self.admin.request("/api/users",{"username":"fixture.retired","name":"Fictional retiree","department":"PLN","role":"staff","password":"fixture-password-123"})
        target = next(u for u in self.admin.request('/api/users') if u['username']=='fixture.retired')
        retired = self.client("fixture.retired")
        rid = self.admin.request("/api/new",{"cells":{"Subject":"Fictional retained assignment","Assigned to":"PLN"},"assigned_user_id":target["id"]})["id"]
        self.admin.request("/api/account-purge",{"id":target["id"],"confirmation":target["username"]},expected=400)
        self.admin.request("/api/account-archive",{"id":target["id"]})
        self.admin.request("/api/account-purge",{"id":target["id"],"confirmation":"wrong"},expected=400)
        self.admin.request("/api/account-purge",{"id":target["id"],"confirmation":target["username"]})
        self.assertIsNone(retired.request('/api/me')['user'])
        self.assertNotIn(target['id'],[u['id'] for u in self.admin.request('/api/users')])
        self.admin.request("/api/account-restore",{"id":target["id"]},expected=400)
        self.admin.request("/api/account-recovery",{"id":target["id"]},expected=400)
        self.admin.request("/api/users",{"username":"fixture.retired","name":"Fictional replacement","department":"PLN","role":"staff","password":"fixture-password-123"})
        replacement = self.client("fixture.retired")
        replacement.request('/api/record/'+rid,expected=403)
        self.assertEqual(self.record(rid)['assigned_user_id'],target['id'])
        self.app.init()
        self.assertIn({'code':'PLN','name':'Planning Section'},self.admin.request('/api/departments'))
        row = self.record(rid)
        self.admin.request('/api/save',{'id':rid,'version':row['version'],'cells':row['cells'],'assigned_user_id':None})
        replacement.request('/api/record/'+rid)

    def test_multiple_recipients_keep_division_and_personal_access_separate(self):
        for username,division in [("fixture.multi.peer","OPS"),("fixture.multi.hidden","OPS"),("fixture.multi.afs","AFS")]:
            self.admin.request('/api/users',{'username':username,'name':username,'department':division,'role':'staff','password':'fixture-password-123'})
        users={u['username']:u for u in self.admin.request('/api/users')}
        ops=self.users['fixture.ops']['id'];peer=users['fixture.multi.peer']['id']
        groups=[{'division':'OPS','user_ids':[ops,peer]},{'division':'AFS','user_ids':[]}]
        rid=self.admin.request('/api/new',{'cells':{'Subject':'Fictional joint recipient memo'},'assignments':groups})['id']
        original=self.record(rid)
        self.assertEqual(original['assignments'],groups)
        self.assertEqual(original['cells']['Assigned to'],'OPS / AFS')
        self.assertEqual(original['assigned_user_ids'],[ops,peer])
        self.assertEqual(original['shared_divisions'],['AFS'])
        self.client('fixture.multi.hidden').request('/api/record/'+rid,expected=403)
        self.assertNotIn(rid,[r['id'] for r in self.client('fixture.multi.hidden').request('/api/register')])
        chosen=self.client('fixture.ops');second=self.client('fixture.multi.peer')
        chosen.request('/api/acknowledge',{'id':rid,'version':original['version']})
        self.assertFalse(chosen.request('/api/record/'+rid)['is_new'])
        self.assertTrue(second.request('/api/record/'+rid)['is_new'])
        afs=self.client('fixture.afs');afs.request('/api/acknowledge',{'id':rid,'version':original['version']})
        self.assertFalse(self.client('fixture.multi.afs').request('/api/record/'+rid)['is_new'])
        # A recipient cannot turn a private assignment into a division-wide one.
        chosen.request('/api/save',{'id':rid,'version':original['version'],'cells':{**original['cells'],'Status':'Ongoing'},'assignments':[{'division':'OPS','user_ids':[]}]})
        saved=self.record(rid);self.assertEqual(saved['assignments'],groups)
        self.assertEqual(saved['routing_revision'],original['routing_revision'])
        self.client('fixture.multi.hidden').request('/api/record/'+rid,expected=403)
        # Status-only administrator edits preserve all recipients as well.
        self.admin.request('/api/save',{'id':rid,'version':saved['version'],'cells':saved['cells']})
        self.assertEqual(self.record(rid)['assignments'],groups)
        # Recipient changes invalidate prior routing acknowledgements.
        saved=self.record(rid)
        updated=[{'division':'OPS','user_ids':[ops]},{'division':'AFS','user_ids':[]}]
        self.admin.request('/api/save',{'id':rid,'version':saved['version'],'cells':saved['cells'],'assignments':updated})
        self.assertEqual(self.record(rid)['routing_revision'],saved['routing_revision']+1)
        second.request('/api/record/'+rid,expected=403)
        self.assertTrue(chosen.request('/api/record/'+rid)['is_new'])

    def test_invalid_recipient_groups_are_atomic_and_legacy_assignments_survive(self):
        ops=self.users['fixture.ops']['id'];afs=self.users['fixture.afs']['id']
        before=len(self.admin.request('/api/register'))
        for groups in [[{'division':'OPS','user_ids':[afs]}],
                       [{'division':'OPS','user_ids':[ops,ops]}],
                       [{'division':'OPS','user_ids':[]},{'division':'OPS','user_ids':[]}],
                       [{'division':'OPS','user_ids':[True]}],
                       [{'division':'MISSING','user_ids':[]}]]:
            self.admin.request('/api/new',{'cells':{'Subject':'Fictional invalid recipients'},'assignments':groups},expected=400)
        self.assertEqual(len(self.admin.request('/api/register')),before)
        preview=self.admin.request('/api/preview',{},upload=('Division-matrix.csv',b'Subject,Assigned Division\nFictional division import,OPS / AFS\n'))
        dataset=preview['datasets'][0];self.assertIn('assigned',dataset['mappings'])
        imported=self.admin.request('/api/import',{'token':preview['token'],'datasets':[{'index':0,'mappings':dataset['mappings']}]})
        row=next(r for r in self.admin.request('/api/register') if r['collection_id'] in imported['collections'])
        self.assertEqual(set(row['departments']),{'OPS','AFS'})
        rid=self.admin.request('/api/new',{'cells':{'Subject':'Fictional legacy private record','Assigned to':'OPS'},'assigned_user_id':ops})['id']
        with self.app.connect() as c:c.execute('UPDATE records SET assignments=NULL WHERE id=?',(rid,))
        self.app.init()
        self.assertEqual(self.record(rid)['assignments'],[{'division':'OPS','user_ids':[ops]}])
        self.client('fixture.afs').request('/api/record/'+rid,expected=403)
        self.client('fixture.ops').request('/api/record/'+rid)
        row=self.record(rid)
        self.admin.request('/api/save',{'id':rid,'version':row['version'],'cells':row['cells'],'assignments':[{'division':'OPS','user_ids':[afs]}]},expected=400)
        self.assertEqual(self.record(rid)['version'],row['version'])

    def test_one_subject_multiple_recipient_slip_has_independent_print_only_rows(self):
        from zipfile import ZipFile
        ops=self.users['fixture.ops']['id'];afs=self.users['fixture.afs']['id']
        groups=[{'division':'OPS','user_ids':[ops]},{'division':'AFS','user_ids':[afs]}]
        rid=self.admin.request('/api/new',{'cells':{'Subject':'Fictional one subject two recipients'},'assignments':groups})['id']
        original=self.record(rid);draft=self.admin.request('/api/slip-draft',{'ids':[rid]})
        self.assertEqual(len(draft['rows']),2)
        self.assertEqual(len({r['row_key'] for r in draft['rows']}),2)
        for index,row in enumerate(draft['rows']):
            row.pop('reference');row.pop('calendar_date',None);row.update(date='2026-12-0'+str(index+1),time=['08:15 AM','02:45 PM'][index])
        with self.app.connect() as c:
            record=self.app.get_record(c,rid)
            raw=self.app.batch_document(c,[record],'combined',draft)
            direct=self.app.filled_docx(record,c.execute('SELECT * FROM events WHERE record_id=? ORDER BY id',(rid,)).fetchall())
        for raw_file in [raw,direct]:
            with ZipFile(io.BytesIO(raw_file)) as z:
                xml=z.read('word/document.xml').decode()
                self.assertFalse('fixture.ops' in xml);self.assertFalse('fixture.afs' in xml);self.assertTrue('OPS' in xml and 'AFS' in xml)
        with ZipFile(io.BytesIO(raw)) as z:
            xml=z.read('word/document.xml').decode();self.assertIn('08:15 AM',xml);self.assertIn('02:45 PM',xml)
        self.assertEqual(self.record(rid)['cells'],original['cells'])
        self.assertEqual(self.record(rid)['version'],original['version'])
        forged={**draft,'rows':[{**draft['rows'][0],'row_key':'forged'},draft['rows'][1]]}
        self.admin.request('/api/print-job',{'ids':[rid],'mode':'combined','draft':forged},expected=400)
        stale={**draft,'rows':[{**r,'version':0} for r in draft['rows']]}
        self.admin.request('/api/print-job',{'ids':[rid],'mode':'combined','draft':stale},expected=400)

    def test_shared_slip_overrides_are_validated_and_print_only(self):
        from zipfile import ZipFile
        ids = [self.admin.request('/api/new',{'cells':{'Subject':'Fictional slip '+str(i),'Assigned to':'ORD'}})['id'] for i in range(2)]
        originals = [self.record(rid) for rid in ids]
        draft = self.admin.request('/api/slip-draft',{'ids':ids})
        draft['subject']='Combined subject for printing'
        for i,row in enumerate(draft['rows']):
            row.pop('reference');row.pop('calendar_date',None)
            row.update(subject='Print subject '+str(i),date='2026-11-27',time='09:30 AM',note='Print-only note')
        with self.app.connect() as c:
            output=self.app.batch_document(c,[self.app.get_record(c,rid) for rid in ids],'combined',draft)
        with ZipFile(io.BytesIO(output)) as archive:
            xml=archive.read('word/document.xml').decode()
            self.assertIn('Combined subject for printing',xml)
            self.assertFalse('Print subject 0' in xml);self.assertTrue('Print-only note' in xml)
            self.assertIn('09:30 AM',xml)
            for original in originals:self.assertIn(original['cells']['Ref. No.'],xml)
        for rid,original in zip(ids,originals):
            self.assertEqual(self.record(rid)['cells'],original['cells'])
            self.assertEqual(self.record(rid)['version'],original['version'])
        stale={**draft,'rows':[{**row,'version':0} for row in draft['rows']]}
        self.admin.request('/api/print-job',{'ids':ids,'mode':'combined','draft':stale},expected=400)
        forged={**draft,'rows':[{**draft['rows'][0],'reference':'FAKE'},draft['rows'][1]]}
        self.admin.request('/api/print-job',{'ids':ids,'mode':'combined','draft':forged},expected=400)

    def test_comments_are_private_versioned_and_retained_after_review(self):
        staff=self.client('fixture.ops')
        rid=self.admin.request('/api/new',{'cells':{'Subject':'Fictional comments workflow','Assigned to':'OPS'},'assigned_user_id':self.users['fixture.ops']['id']})['id']
        row=self.record(rid)
        staff.request('/api/save',{'id':rid,'version':row['version'],'cells':row['cells'],'comment_text':'Too early'},expected=400)
        staff.request('/api/save',{'id':rid,'version':row['version'],'cells':{**row['cells'],'Status':'For Comment'},'comment_text':'Please verify the attachment.'})
        updated=self.record(rid)
        self.assertEqual(updated['comment_text'],'Please verify the attachment.')
        self.assertTrue(any('Please verify the attachment.' in e['message'] and 'fixture.ops' in e['actor'] for e in updated['events']))
        self.client('fixture.review').request('/api/record/'+rid,expected=403)
        staff.request('/api/save',{'id':rid,'version':row['version'],'cells':row['cells'],'comment_text':'Stale edit'},expected=409)
        staff.request('/api/save',{'id':rid,'version':updated['version'],'cells':{**updated['cells'],'Status':'For Signature'}})
        final=self.record(rid)
        self.assertEqual(final['comment_text'],updated['comment_text'])
        staff.request('/api/acknowledge',{'id':rid,'version':final['version']})
        self.assertEqual(self.record(rid)['cells']['Status'],'For Signature')
        self.app.init()
        self.assertEqual(self.record(rid)['comment_text'],updated['comment_text'])

    def test_shared_acknowledgement_is_per_department_and_routing_revision(self):
        self.admin.request('/api/users',{'username':'fixture.ackpeer','name':'Fictional shared inbox peer','department':'OPS','role':'staff','password':'fixture-password-123'})
        ops=self.client('fixture.ops');peer=self.client('fixture.ackpeer');afs=self.client('fixture.afs')
        rid=self.admin.request('/api/new',{'cells':{'Subject':'Fictional joint receipt','Assigned to':'OPS / AFS'}})['id']
        row=self.record(rid)
        self.assertTrue(peer.request('/api/record/'+rid)['is_new'])
        ops.request('/api/acknowledge',{'id':rid,'version':row['version']})
        self.assertFalse(peer.request('/api/record/'+rid)['is_new'])
        self.assertEqual(peer.request('/api/record/'+rid)['acknowledged_by'],'fixture.ops')
        self.assertTrue(afs.request('/api/record/'+rid)['is_new'])
        peer.request('/api/acknowledge',{'id':rid,'version':row['version']})
        self.assertEqual(sum('Document acknowledged for OPS' in e['message'] for e in self.record(rid)['events']),1)
        afs.request('/api/acknowledge',{'id':rid,'version':row['version']})
        self.assertFalse(afs.request('/api/record/'+rid)['is_new'])
        self.admin.request('/api/save',{'id':rid,'version':row['version'],'cells':{**row['cells'],'Requested Actions':'5 - Comment/Recommendation'}})
        self.assertTrue(peer.request('/api/record/'+rid)['is_new'])
        self.assertTrue(afs.request('/api/record/'+rid)['is_new'])

    def test_inter_division_receipts_track_every_named_recipient(self):
        self.admin.request('/api/users',{'username':'fixture.receipt.peer','name':'Fictional second recipient',
            'department':'OPS','role':'staff','password':'fixture-password-123'})
        users={u['username']:u for u in self.admin.request('/api/users')}
        groups=[{'division':'OPS','user_ids':[self.users['fixture.ops']['id'],users['fixture.receipt.peer']['id']]},
                {'division':'AFS','user_ids':[self.users['fixture.afs']['id']]}]
        rid=self.admin.request('/api/new',{'cells':{'Subject':'Fictional named inter-division routing'},'assignments':groups})['id']
        row=self.record(rid)
        self.assertTrue(row['is_inter_division'])
        self.assertFalse(row['can_acknowledge'])
        self.assertEqual(len(row['routing_receipts']),3)
        self.assertTrue(all(r['at'] is None for r in row['routing_receipts']))
        self.admin.request('/api/acknowledge',{'id':rid,'version':row['version']},expected=403)
        ops=self.client('fixture.ops');peer=self.client('fixture.receipt.peer');afs=self.client('fixture.afs')
        self.assertNotIn('routing_receipts',ops.request('/api/record/'+rid))
        ops.request('/api/acknowledge',{'id':rid,'version':row['version']-1},expected=409)
        ops.request('/api/acknowledge',{'id':rid,'version':row['version']})
        ops.request('/api/acknowledge',{'id':rid,'version':row['version']})
        self.assertFalse(ops.request('/api/record/'+rid)['can_acknowledge'])
        self.assertTrue(peer.request('/api/record/'+rid)['can_acknowledge'])
        self.assertTrue(peer.request('/api/record/'+rid)['is_new'])
        receipts={r['user_id']:r for r in self.record(rid)['routing_receipts']}
        self.assertTrue(receipts[self.users['fixture.ops']['id']]['at'])
        self.assertIsNone(receipts[users['fixture.receipt.peer']['id']]['at'])
        self.assertIsNone(receipts[self.users['fixture.afs']['id']]['at'])
        peer.request('/api/acknowledge',{'id':rid,'version':row['version']})
        afs.request('/api/acknowledge',{'id':rid,'version':row['version']})
        current=self.record(rid)
        self.assertTrue(all(r['at'] for r in current['routing_receipts']))
        self.assertEqual(sum(e['message']=='Document acknowledged' for e in current['events']),3)
        self.assertTrue(self.client('fixture.records').request('/api/record/'+rid)['routing_receipts'])
        # A new routing revision starts a fresh receipt list; historical events remain.
        self.admin.request('/api/save',{'id':rid,'version':current['version'],
            'cells':{**current['cells'],'Requested Actions':'5 - Comment/Recommendation'},'assignments':groups})
        self.assertTrue(all(r['at'] is None for r in self.record(rid)['routing_receipts']))
        self.assertTrue(ops.request('/api/record/'+rid)['is_new'])

    def test_shared_inter_division_members_keep_individual_receipts(self):
        self.admin.request('/api/users',{'username':'fixture.shared.second','name':'Fictional shared second member',
            'department':'OPS','role':'staff','password':'fixture-password-123'})
        rid=self.admin.request('/api/new',{'cells':{'Subject':'Fictional shared inter-division routing','Assigned to':'OPS / AFS'}})['id']
        row=self.record(rid);ops=self.client('fixture.ops');peer=self.client('fixture.shared.second')
        ops.request('/api/acknowledge',{'id':rid,'version':row['version']})
        after=peer.request('/api/record/'+rid)
        self.assertFalse(after['is_new'])  # One receipt still clears New for the division.
        self.assertTrue(after['can_acknowledge'])  # Additional members can record their own.
        peer.request('/api/acknowledge',{'id':rid,'version':row['version']})
        peer.request('/api/acknowledge',{'id':rid,'version':row['version']})
        self.assertFalse(peer.request('/api/record/'+rid)['can_acknowledge'])
        receipts={r['division']:r for r in self.record(rid)['routing_receipts']}
        self.assertEqual({r['name'] for r in receipts['OPS']['members']},
                         {'fixture.ops','Fictional shared second member'})
        self.assertIsNone(receipts['AFS']['at'])
        self.assertTrue(self.client('fixture.afs').request('/api/record/'+rid)['is_new'])
        viewer=self.client('fixture.review')
        self.assertFalse(viewer.request('/api/record/'+rid)['can_acknowledge'])
        viewer.request('/api/acknowledge',{'id':rid,'version':row['version']},expected=403)
        # Upgrade an older division receipt without asking its author to acknowledge again.
        with self.app.connect() as c:
            c.execute('DELETE FROM acknowledgements WHERE record_id=? AND user_id=?',(rid,self.users['fixture.ops']['id']))
            c.execute('DELETE FROM division_member_acknowledgements WHERE record_id=? AND user_id=?',(rid,self.users['fixture.ops']['id']))
            c.execute("DELETE FROM app_metadata WHERE key='personal_shared_receipts_v1'")
        self.app.init();self.app.init()
        self.assertTrue(ops.request('/api/record/'+rid)['personally_acknowledged_at'])
        self.assertFalse(ops.request('/api/record/'+rid)['can_acknowledge'])
        # A later transfer must not move the member's old receipt to AFS.
        target=next(u for u in self.admin.request('/api/users') if u['username']=='fixture.shared.second')
        self.admin.request('/api/account-update',{**target,'department':'AFS'})
        peer=self.client('fixture.shared.second')
        receipts={r['division']:r for r in self.record(rid)['routing_receipts']}
        self.assertEqual({r['name'] for r in receipts['OPS']['members']},
                         {'fixture.ops','Fictional shared second member'})
        self.assertEqual(receipts['AFS']['members'],[])
        self.assertTrue(peer.request('/api/record/'+rid)['can_acknowledge'])
        peer.request('/api/acknowledge',{'id':rid,'version':row['version']})
        receipts={r['division']:r for r in self.record(rid)['routing_receipts']}
        self.assertEqual([r['name'] for r in receipts['AFS']['members']],['Fictional shared second member'])

    def test_excel_export_keeps_letterhead_and_continuous_columns(self):
        from openpyxl import load_workbook
        from zipfile import ZipFile
        from xml.etree import ElementTree as ET
        subject='Fictional full-width memorandum subject '*6
        rid=self.admin.request('/api/new',{'cells':{'Subject':subject,'Assigned to':'OPS / AFS',
            'Requested Actions':'Please review the complete memorandum','Action Taken':'Under review'}})['id']
        raw=self.admin.request('/api/export',{'ids':[rid],'format':'xlsx'})
        sheet=load_workbook(io.BytesIO(raw)).active
        self.assertEqual(sheet.freeze_panes,'A9')
        self.assertIn('NATIONAL COMMISSION OF SENIOR CITIZENS',sheet['B2'].value)
        self.assertTrue(all(r.max_row<=6 for r in sheet.merged_cells.ranges))
        headings={cell.value:cell.column for cell in sheet[8]}
        self.assertEqual(sheet.cell(9,headings['Subject']).value,subject)
        self.assertEqual(sheet.cell(9,headings['Assigned to']).value,'OPS / AFS')
        self.assertTrue(sheet.cell(9,headings['Subject']).alignment.wrap_text)
        self.assertEqual(sheet.auto_filter.ref.split(':')[0],'A8')
        with ZipFile(io.BytesIO(raw)) as archive:
            xml=ET.fromstring(archive.read('xl/worksheets/sheet1.xml'))
            ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
            pane=xml.find('s:sheetViews/s:sheetView/s:pane',ns)
            self.assertNotIn('xSplit',pane.attrib)
            self.assertEqual(pane.attrib['ySplit'],'8')
            self.assertEqual(pane.attrib['activePane'],'bottomLeft')
            self.assertTrue(any(name.startswith('xl/media/') for name in archive.namelist()))

    def test_centered_slips_use_action_taken_and_preserve_official_assets(self):
        from zipfile import ZipFile
        from lxml import etree
        from routing import NS,W
        ids=[self.admin.request('/api/new',{'cells':{'Subject':'Fictional readable slip '+str(i),'Assigned to':'OPS','Requested Actions':'Do not print requested action'}})['id'] for i in range(2)]
        for rid in ids:
            row=self.record(rid)
            self.admin.request('/api/save',{'id':rid,'version':row['version'],'cells':{**row['cells'],'Action Taken':'Reviewed supporting documents and prepared response.'}})
        draft=self.admin.request('/api/slip-draft',{'ids':ids})
        self.assertEqual(draft['rows'][0]['note'],'Reviewed supporting documents and prepared response.')
        with self.app.connect() as c:
            record=self.app.get_record(c,ids[0]);events=list(c.execute('SELECT * FROM events WHERE record_id=?',(ids[0],)))
            outputs=[self.app.filled_docx(record,events),self.app.batch_document(c,[self.app.get_record(c,rid) for rid in ids],'combined')]
        with ZipFile(self.app.ROOT/'templates/routing-slip.docx') as source:
            for output in outputs:
                with ZipFile(io.BytesIO(output)) as z:
                    for name in source.namelist():
                        if name!='word/document.xml':self.assertEqual(z.read(name),source.read(name),name)
                    root=etree.fromstring(z.read('word/document.xml'))
                    text=' '.join(root.xpath('//w:t/text()',namespaces=NS))
                    self.assertIn('Reviewed supporting documents',text)
                    self.assertNotIn('Do not print requested action',text)
                    for table in root.findall('w:body/w:tbl',NS)[1::2]:
                        for row in table.findall('w:tr',NS)[2:]:
                            self.assertEqual(row.find('w:trPr/w:trHeight',NS).get(W+'hRule'),'exact')
                            for cell in row.findall('w:tc',NS):
                                self.assertEqual(cell.find('w:p/w:pPr/w:jc',NS).get(W+'val'),'center')
                                self.assertEqual(cell.find('w:tcPr/w:vAlign',NS).get(W+'val'),'center')
                                self.assertEqual(cell.find('w:p/w:r/w:rPr/w:sz',NS).get(W+'val'),'20')

    def test_record_year_and_cached_preview_keep_access_checks(self):
        imported=self.admin.request('/api/preview',{},upload=('Fictional-years.csv',b'Subject,Ref. No.,Hard Copy Routed,Assigned to\nOlder memo,RO1-MEMO-2024-00001,2026-11-27,OPS\nLegacy memo,External-99,2023-09-30,OPS\n'))
        result=self.admin.request('/api/import',{'token':imported['token'],'datasets':[{'index':0,'mappings':imported['datasets'][0]['mappings']}]})
        rows=self.admin.request('/api/records?collection='+result['collections'][0])
        self.assertEqual([r['year'] for r in rows],['2023','2024'])
        rid=rows[0]['id'];row=self.record(rid)
        self.admin.request('/api/attach',{'record':rid,'version':row['version'],'kind':'MOV'},upload=('Fictional.txt',b'Fictional cached preview'))
        fid=next(f['id'] for f in self.record(rid)['files'] if f['name']=='Fictional.txt')
        owner=self.client('fixture.ops')
        self.assertEqual(owner.request('/api/file-preview/'+fid),owner.request('/api/file-preview/'+fid))
        row=self.record(rid)
        self.admin.request('/api/save',{'id':rid,'version':row['version'],'cells':{**row['cells'],'Assigned to':'AFS'}})
        owner.request('/api/file-preview/'+fid,expected=403)


if __name__ == "__main__":
    unittest.main()
