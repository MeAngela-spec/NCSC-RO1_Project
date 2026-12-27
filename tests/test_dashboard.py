"""Dashboard counts and drill-down share access rules and bounded output."""
import json
from pathlib import Path
import tempfile
import sys
import unittest
from desktop_runtime import HostService
from self_check import Client


class DashboardTests(unittest.TestCase):
    def setUp(self):
        old=sys.modules.pop("app",None)
        def restore():
            sys.modules.pop("app",None)
            if old is not None: sys.modules["app"]=old
        self.addCleanup(restore)
        self.temp=tempfile.TemporaryDirectory(prefix="ncsc-dashboard-")
        self.addCleanup(self.temp.cleanup)
        self.service=HostService(Path(self.temp.name)/"data",port=0,address="127.0.0.1")
        self.service.start()
        self.addCleanup(self.service.stop)
        self.backend=self.service.backend
        self.admin=Client(self.service.local_url)
        self.admin.request("/api/setup",{"username":"fixture.dashboard","name":"Fixture Admin","password":"fixture-password-123"})
        self.admin.csrf=self.admin.request("/api/me")["csrf"]
        self.day=self.admin.request("/api/dashboard")["today"]

    def member(self,username,dept,role):
        self.admin.request("/api/users",{"username":username,"name":username,"department":dept,"role":role,"password":"fixture-password-123"})
        client=Client(self.service.local_url)
        client.request("/api/login",{"username":username,"password":"fixture-password-123"})
        client.csrf=client.request("/api/me")["csrf"]
        uid=client.request("/api/me")["user"]["id"]
        return client,uid

    def detail(self,client,metric,**params):
        from urllib.parse import urlencode
        return client.request("/api/dashboard?"+urlencode({"metric":metric,**params}))

    def test_daily_distinct_records_access_and_status_transition(self):
        ops,uid=self.member("fixture.ops","OPS","staff")
        afs,_=self.member("fixture.afs","AFS","staff")
        viewer,_=self.member("fixture.viewer","OPS","viewer")
        internal=self.admin.request("/api/new",{"register_key":"internal-1","internal_direction":"incoming",
            "cells":{"SUBJECT":"Internal fixture","DATE RECEIVED":self.day,"Status":"Pending"},
            "assignments":[{"division":"OPS","user_ids":[uid]}]})["id"]
        external=self.admin.request("/api/new",{"cells":{"Subject":"External fixture","Hard Copy Routed":self.day,"Assigned to":"AFS"}})["id"]
        first=self.admin.request("/api/dashboard")
        self.assertEqual(first["metrics"]["registered"],2)
        self.assertEqual(first["metrics"]["forwarded"],2)
        self.assertEqual(first["metrics"]["received"],1)
        self.assertEqual(first["kinds"],{"internal":1,"external":1})
        self.assertEqual(first["actions"]["unacknowledged"],2)
        self.assertEqual(self.detail(ops,"registered")["total"],1)
        self.assertEqual(self.detail(afs,"registered")["rows"][0]["id"],external)
        self.assertEqual(self.detail(viewer,"registered")["total"],0)
        self.assertEqual(set(viewer.request("/api/dashboard")["actions"]),{"deadlines"})
        viewer.request("/api/dashboard?metric=classification",expected=400)
        returned=self.detail(self.admin,"registered")["rows"]
        self.assertEqual({r["kind"] for r in returned},{"Internal","External"})
        self.assertTrue(all("worksheet" in r and "cells" not in r for r in returned))
        row=ops.request("/api/record/"+internal)
        ops.request("/api/acknowledge",{"id":internal,"version":row["version"]})
        for status in ("Completed","Completed"):
            row=ops.request("/api/record/"+internal)
            ops.request("/api/save",{"id":internal,"version":row["version"],"cells":{**row["cells"],"Status":status}})
        counts=self.admin.request("/api/dashboard")
        self.assertEqual(counts["metrics"]["acknowledged"],1)
        self.assertEqual(counts["metrics"]["updated"],1)
        self.assertEqual(counts["metrics"]["completed"],1)
        self.assertEqual(counts["actions"]["unacknowledged"],1)
        self.assertEqual(self.detail(self.admin,"completed")["rows"][0]["id"],internal)
        self.assertEqual(self.detail(self.admin,"registered",day="2000-01-01")["total"],0)
        self.assertEqual(self.admin.request("/api/dashboard?day=2000-01-01")["actions"]["unacknowledged"],1)

    def test_large_counts_and_paginated_receipts_without_hydrating_records(self):
        seeded=self.admin.request("/api/new",{"register_key":"internal-1","internal_direction":"incoming",
            "cells":{"SUBJECT":"Fixture","DATE RECEIVED":self.day,"Status":"Pending"}})
        with self.backend.connect() as c:
            cells=json.dumps({"SUBJECT":"Fictional load","DATE RECEIVED":self.day,"Status":"Pending"})
            c.executemany("INSERT INTO records(id,collection_id,cells,created,internal_direction) VALUES(?,?,?,?,?)",
                          [(f"fixture-{i:05}",seeded["collection"],cells,self.day+"T00:00:00+08:00","incoming") for i in range(9999)])
        user=self.admin.request("/api/me")["user"]
        with self.backend.connect() as c:
            queries=[]
            c.set_trace_callback(queries.append)
            result=self.backend.dashboard_snapshot(c,user)
            self.assertEqual(result["metrics"]["received"],10000)
            self.assertEqual(result["total"],10000)
            self.assertLessEqual(len(queries),7)
            self.assertFalse(any("FROM files" in q or "record_sources" in q for q in queries))
            self.assertLess(len(json.dumps(result)),15000)
        first=self.detail(self.admin,"received",page=1)
        second=self.detail(self.admin,"received",page=2)
        self.assertEqual(first["total"],10000)
        self.assertEqual(len(first["rows"]),25)
        self.assertFalse({r["id"] for r in first["rows"]}&{r["id"] for r in second["rows"]})


if __name__=="__main__":
    unittest.main()
