"""NCSC RO1 offline LAN document register. Python 3.11+."""
import argparse
import csv
import hashlib
import hmac
import html
import io
import json
import mimetypes
import os
import re
from pathlib import Path
import secrets
import copy
import shutil
import subprocess
import tempfile
from zipfile import ZipFile
import sqlite3
import sys
import threading
import time
import urllib.parse
import uuid
import ipaddress
from datetime import date, datetime, timedelta, timezone
from datetime import datetime as DateParser
from contextlib import contextmanager
from email.parser import BytesParser
from email.policy import default
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from render_cache import RenderCache
from register_catalog import CATALOG, definition, by_sheet, source_mapping, source_dataset
from register_scope import bind_destination, direction_for

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "vendor"))
sys.path.insert(0, str(ROOT))
DATA = Path(os.environ.get("NCSC_DATA", ROOT / "data"))
DATA.mkdir(parents=True, exist_ok=True)
FILES = DATA / "files"
FILES.mkdir(exist_ok=True)
DRAFTS = DATA / "drafts"
DRAFTS.mkdir(exist_ok=True)
DB = DATA / "register.sqlite3"
LOCK = threading.Lock()
SESSIONS = {}
LOGIN_ATTEMPTS = {}
RENDER_CACHE = RenderCache()
DEPARTMENTS = {"ORD": "Office of the Regional Director", "AFS": "Administrative and Finance Section", "OPS": "Operations"}
ACTIONS = ["Approved", "Disapproved", "Request Initial/Signature", "Appropriate Staff Action",
           "Comment/Recommendation", "Rewrite/Redraft", "For Reference/Information",
           "See Me / Call Me", "File"]
STANDARD = ["Hard Copy Routed", "Ref. No.", "Subject", "Assigned to", "Requested Actions",
            "Action Taken", "MOV 1", "MOV 2", "Status"]
ALIASES = {
    "refno": "reference", "referenceno": "reference", "referencenumber": "reference", "drn": "reference",
    "subject": "subject", "assignedto": "assigned", "requestedactions": "action",
    "requestedaction": "action", "status": "status", "hardcopyroute": "hard",
    "hardcopyrouted": "hard", "actiontaken":"taken", "hardcopyroutedon": "hard",
    "title":"subject", "documentsubject":"subject", "documenttitle":"subject",
    "referencenumber":"reference", "documentno":"reference", "documentnumber":"reference",
    "assigneddepartment":"assigned", "assigneddivision":"assigned", "responsibledivision":"assigned", "division":"assigned", "responsibleoffice":"assigned", "assignedoffice":"assigned",
    "actionrequired":"action", "requestedaction":"action", "documentstatus":"status",
}
def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")

class WorkspaceConnection(sqlite3.Connection):
    """Commit/rollback and release the SQLite file handle on context exit."""
    def __exit__(self, *error):
        try:
            return super().__exit__(*error)
        finally:
            self.close()

def connect():
    c = sqlite3.connect(DB, timeout=30, factory=WorkspaceConnection)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 240000).hex()
    return salt + ":" + digest

def password_ok(password, stored):
    return hmac.compare_digest(password_hash(password, stored.split(":")[0]), stored)

def init():
    with connect() as c:
        c.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL, name TEXT NOT NULL, role TEXT NOT NULL, department TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS collections(id TEXT PRIMARY KEY, name TEXT NOT NULL, columns TEXT NOT NULL,
            mappings TEXT NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY, collection_id TEXT NOT NULL REFERENCES collections(id),
            cells TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS files(id TEXT PRIMARY KEY, record_id TEXT REFERENCES records(id),
            collection_id TEXT REFERENCES collections(id), name TEXT NOT NULL, path TEXT NOT NULL, kind TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, record_id TEXT NOT NULL REFERENCES records(id),
            at TEXT NOT NULL, actor TEXT NOT NULL, message TEXT NOT NULL, route TEXT);
        """)
        user_columns = {row["name"] for row in c.execute("PRAGMA table_info(users)")}
        if "recovery" not in user_columns:
            c.execute("ALTER TABLE users ADD COLUMN recovery TEXT")
        for column, definition in {"active":"INTEGER NOT NULL DEFAULT 1", "account_type":"TEXT NOT NULL DEFAULT 'individual'", "archived_at":"TEXT", "deleted_at":"TEXT"}.items():
            if column not in user_columns:
                c.execute("ALTER TABLE users ADD COLUMN " + column + " " + definition)
                if column == "account_type":
                    c.execute("UPDATE users SET account_type='department' WHERE UPPER(username) IN ('ORD','AFS','OPS')")
        record_columns = {row["name"] for row in c.execute("PRAGMA table_info(records)")}
        if "deleted_at" not in record_columns:
            c.execute("ALTER TABLE records ADD COLUMN deleted_at TEXT")
        if "assigned_user_id" not in record_columns:
            c.execute("ALTER TABLE records ADD COLUMN assigned_user_id INTEGER REFERENCES users(id)")
        if "assignments" not in record_columns:
            c.execute("ALTER TABLE records ADD COLUMN assignments TEXT")
        if "routing_revision" not in record_columns:
            c.execute("ALTER TABLE records ADD COLUMN routing_revision INTEGER NOT NULL DEFAULT 1")
        if 'internal_direction' not in record_columns:
            c.execute("ALTER TABLE records ADD COLUMN internal_direction TEXT NOT NULL DEFAULT ''")
        if 'register_override' not in record_columns:
            c.execute("ALTER TABLE records ADD COLUMN register_override TEXT NOT NULL DEFAULT ''")
        if "comment_text" not in record_columns:
            c.execute("ALTER TABLE records ADD COLUMN comment_text TEXT NOT NULL DEFAULT ''")
        if "pending_assignments" not in record_columns:
            c.execute("ALTER TABLE records ADD COLUMN pending_assignments TEXT NOT NULL DEFAULT '[]'")
        file_columns = {row["name"] for row in c.execute("PRAGMA table_info(files)")}
        if "slot" not in file_columns:
            c.execute("ALTER TABLE files ADD COLUMN slot INTEGER NOT NULL DEFAULT 1")
            c.execute("UPDATE files SET slot=2 WHERE UPPER(kind) LIKE '%MOV%2%'")
        c.executescript("""
            CREATE TABLE IF NOT EXISTS reference_sequence(year INTEGER PRIMARY KEY,last INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS memo_reference_sequence(year INTEGER PRIMARY KEY,last INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS document_reference_sequence(prefix TEXT NOT NULL,year INTEGER NOT NULL,last INTEGER NOT NULL,PRIMARY KEY(prefix,year));
            CREATE TABLE IF NOT EXISTS reference_ledger(reference TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS app_metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        """)
        c.execute("""CREATE INDEX IF NOT EXISTS record_reference_index ON records(json_extract(cells, '$."Ref. No."'))""")
        collection_columns = {row['name'] for row in c.execute('PRAGMA table_info(collections)')}
        if 'register_key' not in collection_columns:
            c.execute("ALTER TABLE collections ADD COLUMN register_key TEXT NOT NULL DEFAULT ''")
        # Recover only recognized worksheet names; never guess from document content.
        for row in c.execute("SELECT id,name FROM collections WHERE register_key='' ").fetchall():
            original = by_sheet(row['name'].split(' · ')[-1])
            if original:c.execute('UPDATE collections SET register_key=? WHERE id=?',(original['key'],row['id']))
        seed_reference_ledger(c)
        migrate_columns(c)
        c.execute("""CREATE TABLE IF NOT EXISTS imports(
            token TEXT PRIMARY KEY, collections TEXT NOT NULL)""")
        migrate_source_names(c)
        c.executescript("""
            CREATE TABLE IF NOT EXISTS record_sources(record_id TEXT PRIMARY KEY REFERENCES records(id), info TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS document_drafts(token TEXT PRIMARY KEY, owner INTEGER NOT NULL, record_id TEXT NOT NULL REFERENCES records(id));
            CREATE TABLE IF NOT EXISTS purged_drafts(token TEXT PRIMARY KEY, owner INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS administration_log(id INTEGER PRIMARY KEY, at TEXT NOT NULL,
                actor TEXT NOT NULL, action TEXT NOT NULL, details TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS pending_file_deletions(path TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS departments(code TEXT PRIMARY KEY COLLATE NOCASE, name TEXT NOT NULL, created TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS acknowledgements(record_id TEXT NOT NULL REFERENCES records(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES users(id), routing_revision INTEGER NOT NULL, at TEXT NOT NULL,
                PRIMARY KEY(record_id,user_id,routing_revision));
            CREATE TABLE IF NOT EXISTS department_acknowledgements(record_id TEXT NOT NULL REFERENCES records(id) ON DELETE CASCADE,
                department TEXT NOT NULL, routing_revision INTEGER NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id), at TEXT NOT NULL,
                PRIMARY KEY(record_id,department,routing_revision));
            CREATE TABLE IF NOT EXISTS division_member_acknowledgements(record_id TEXT NOT NULL REFERENCES records(id) ON DELETE CASCADE,
                department TEXT NOT NULL, routing_revision INTEGER NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id), at TEXT NOT NULL,
                PRIMARY KEY(record_id,department,routing_revision,user_id));
        """)
        division_columns = {row['name'] for row in c.execute('PRAGMA table_info(departments)')}
        for column, declaration in {'archived_at':'TEXT','deleted_at':'TEXT','version':'INTEGER NOT NULL DEFAULT 1'}.items():
            if column not in division_columns:
                c.execute('ALTER TABLE departments ADD COLUMN '+column+' '+declaration)
        c.execute('''CREATE TABLE IF NOT EXISTS division_account_holds(
            code TEXT NOT NULL,user_id INTEGER NOT NULL REFERENCES users(id),was_active INTEGER NOT NULL,
            archived_at TEXT NOT NULL,PRIMARY KEY(code,user_id))''')
        # Retain prior acknowledgements when upgrading from per-person shared receipts.
        if not c.execute("SELECT 1 FROM app_metadata WHERE key='shared_acknowledgements_v1'").fetchone():
            c.execute("""INSERT OR IGNORE INTO department_acknowledgements
                SELECT a.record_id,UPPER(u.department),a.routing_revision,a.user_id,a.at
                FROM acknowledgements a JOIN users u ON u.id=a.user_id JOIN records r ON r.id=a.record_id
                WHERE r.assigned_user_id IS NULL ORDER BY a.at""")
            c.execute("INSERT INTO app_metadata VALUES('shared_acknowledgements_v1',?)", (now(),))
        if not c.execute("SELECT 1 FROM app_metadata WHERE key='personal_shared_receipts_v1'").fetchone():
            c.execute("""INSERT OR IGNORE INTO acknowledgements
                SELECT record_id,user_id,routing_revision,at FROM department_acknowledgements""")
            c.execute("""INSERT OR IGNORE INTO division_member_acknowledgements
                SELECT record_id,department,routing_revision,user_id,at FROM department_acknowledgements""")
            c.execute("INSERT INTO app_metadata VALUES('personal_shared_receipts_v1',?)", (now(),))
        for code,name in DEPARTMENTS.items():
            c.execute("INSERT OR IGNORE INTO departments(code,name,created) VALUES(?,?,?)", (code,name,now()))
        for row in c.execute("SELECT DISTINCT department FROM users WHERE deleted_at IS NULL").fetchall():
            code = row["department"].strip().upper()
            if code:
                c.execute("INSERT OR IGNORE INTO departments(code,name,created) VALUES(?,?,?)", (code,DEPARTMENTS.get(code,code),now()))
        c.executescript("""CREATE INDEX IF NOT EXISTS records_collection_deleted ON records(collection_id,deleted_at);
            CREATE INDEX IF NOT EXISTS files_record ON files(record_id);
            CREATE INDEX IF NOT EXISTS files_collection ON files(collection_id);
            CREATE INDEX IF NOT EXISTS events_record ON events(record_id,id);""")
        finish_file_deletions(c)

def administration_event(c, user, action, details):
    actor = user["name"] + " (" + user["username"] + " / " + user["department"] + ")"
    c.execute("INSERT INTO administration_log(at,actor,action,details) VALUES(?,?,?,?)",
              (now(), actor, action, json.dumps(details)))

def finish_file_deletions(c):
    """Only unlink unused blobs after the database transaction has committed.

    A workbook may be shared by several imported worksheets. Failed filesystem
    cleanup stays queued and is retried on startup or the next permanent delete.
    """
    for row in c.execute("SELECT path FROM pending_file_deletions").fetchall():
        relative = row["path"]
        if c.execute("SELECT 1 FROM files WHERE path=? LIMIT 1", (relative,)).fetchone():
            c.execute("DELETE FROM pending_file_deletions WHERE path=?", (relative,))
            continue
        path = (FILES / relative).resolve()
        if not path.is_relative_to(FILES.resolve()):
            raise ValueError("Invalid stored file path.")
        try:
            path.unlink(missing_ok=True)
            if path.suffix == ".pending":
                path.with_suffix(".json").unlink(missing_ok=True)
        except OSError:
            continue
        c.execute("DELETE FROM pending_file_deletions WHERE path=?", (relative,))
    draft_failures = 0
    for entry in c.execute("SELECT token FROM purged_drafts"):
        token = entry["token"]
        if re.fullmatch(r"[0-9a-f]{32}", token):
            try:
                if (DRAFTS / token).exists():
                    shutil.rmtree(DRAFTS / token)
            except OSError:
                draft_failures += 1
    return c.execute("SELECT COUNT(*) FROM pending_file_deletions").fetchone()[0] + draft_failures

def permanently_delete(c, record, user, commit=True):
    """Remove a deleted record and its owned files, preserving shared imports."""
    rid, cid = record["id"], record["collection_id"]
    paths = [row["path"] for row in c.execute("SELECT path FROM files WHERE record_id=?", (rid,))]
    c.execute("INSERT OR IGNORE INTO purged_drafts SELECT token,owner FROM document_drafts WHERE record_id=?", (rid,))
    c.execute("DELETE FROM document_drafts WHERE record_id=?", (rid,))
    c.execute("DELETE FROM files WHERE record_id=?", (rid,))
    c.execute("DELETE FROM events WHERE record_id=?", (rid,))
    c.execute("DELETE FROM record_sources WHERE record_id=?", (rid,))
    c.execute("DELETE FROM records WHERE id=?", (rid,))
    if not c.execute("SELECT 1 FROM records WHERE collection_id=? LIMIT 1", (cid,)).fetchone():
        paths += [row["path"] for row in c.execute("SELECT path FROM files WHERE collection_id=?", (cid,))]
        c.execute("DELETE FROM files WHERE collection_id=?", (cid,))
        c.execute("DELETE FROM collections WHERE id=?", (cid,))
        for entry in c.execute("SELECT token,collections FROM imports").fetchall():
            original = json.loads(entry["collections"])
            if cid in original:
                c.execute("UPDATE imports SET collections=? WHERE token=?",
                          (json.dumps([value for value in original if value != cid]), entry["token"]))
    for relative in set(paths):
        c.execute("INSERT OR IGNORE INTO pending_file_deletions VALUES(?)", (relative,))
    administration_event(c, user, "Document permanently deleted", {"reference":record["cells"].get("Ref. No.", rid)})
    # Do not erase shared blobs unless their database deletion is durable.
    if commit:
        c.commit()
        return finish_file_deletions(c)
    return 0

def recovery_code():
    return "-".join(secrets.token_hex(3).upper() for _ in range(4))

def invalidate_sessions(user_id):
    for token, session in list(SESSIONS.items()):
        if session["user"] == user_id:
            SESSIONS.pop(token, None)

def editable_columns(user, record):
    if role_editor(user):
        return record["columns"]
    if user["role"] != "staff":
        return []
    return [column for column in record["columns"]
            if column in ("Action Taken", "Status", "MOV 1", "MOV 2") or norm(column) == "datesubmitted"]

def norm(s):
    return "".join(x for x in str(s).lower() if x.isalnum())

def automatic_mapping(headers):
    mapped = {}
    for column in headers:
        key = ALIASES.get(norm(column))
        if key and key not in mapped:
            mapped[key] = column
    return mapped

def value_text(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d")
    return str(value)

CORE_COLUMNS = ["Hard Copy Routed", "Ref. No.", "Subject", "Assigned to",
                "Requested Actions", "Action Taken", "MOV 1", "MOV 2", "Status"]
CORE_KEYS = {"hard":"Hard Copy Routed", "reference":"Ref. No.", "subject":"Subject",
             "assigned":"Assigned to", "action":"Requested Actions", "status":"Status"}
ACTION_TAKEN = ["Acknowledged receipt", "Under review", "Coordinated with concerned office",
                "Prepared response", "Submitted required document", "Forwarded for approval",
                "Approved", "Filed", "Completed"]

def canonical_column(label, mappings=None):
    # Numbered copies of known headers map to the same logical field.
    plain = re.sub(r"\s*\(\d+\)\s*$", "", str(label)).strip()
    key = norm(plain)
    for field, source in (mappings or {}).items():
        if source == label and field in CORE_KEYS:
            return CORE_KEYS[field]
    if key.startswith("actiontaken"):
        return "Action Taken"
    if key in ("mov", "movs", "mov1", "movs1", "meansofverification", "meansofverification1"):
        return "MOV 1"
    if key in ("mov2", "movs2", "meansofverification2"):
        return "MOV 2"
    if key in ("actionstaken", "actiondone"):
        return "Action Taken"
    if key in ("deadline", "duedate", "datesubmitted", "datereceived"):
        return {"deadline":"Deadline", "duedate":"Deadline", "datesubmitted":"Date Submitted", "datereceived":"Date Received"}[key]
    return CORE_KEYS.get(ALIASES.get(key), str(label).strip())

def normalize_table(columns, values, mappings=None):
    targets, extras, extra_names = [], [], {}
    for index, label in enumerate(columns):
        target = canonical_column(label, mappings)
        placeholder = re.fullmatch(r"Column(?:\s*\d+)?(?:\s*\(\d+\))?", str(label), re.I)
        if placeholder:
            if not any(index < len(row) and str(row[index] or "").strip() for row in values):
                targets.append(None)
                continue
            populated = [value_text(row[index]).strip() for row in values if index < len(row) and value_text(row[index]).strip()]
            preceding_empty = index > 0 and not any(value_text(row[index-1]).strip() for row in values if index-1 < len(row))
            if preceding_empty and targets and targets[-1] in CORE_COLUMNS:
                target = targets[-1]
            elif populated == [str(i+1) for i in range(len(populated))]:
                target = "Source row no."
            else:
                number = re.search(r"\d+", str(label))
                target = "Imported field " + (number.group() if number else str(index+1))
        if target not in CORE_COLUMNS:
            target = extra_names.setdefault(target.casefold(), target)
            if target not in extras:
                extras.append(target)
        targets.append(target)
    normalized = []
    for row in values:
        cells = dict.fromkeys(CORE_COLUMNS + extras, "")
        for index, target in enumerate(targets):
            if not target or index >= len(row):
                continue
            text = value_text(row[index]).strip()
            if text and text not in cells[target].split("\n"):
                cells[target] = "\n".join(filter(None, [cells[target], text]))
        normalized.append(cells)
    return CORE_COLUMNS + extras, normalized

def observe_reference(c, value):
    """Reserve imported/manual references and advance the corresponding high-water mark."""
    reference=str(value or '').strip()
    if not reference:return
    c.execute('INSERT OR IGNORE INTO reference_ledger VALUES(?)',(reference.upper(),))
    match=re.fullmatch(r'RO1-([A-Z]+(?:-[A-Z]+)*)-(20\d{2})-(\d+)',reference,re.I)
    if not match:return
    prefix,year,number=match[1].upper(),int(match[2]),int(match[3])
    if prefix=='MEMO':
        c.execute('INSERT INTO memo_reference_sequence VALUES(?,?) ON CONFLICT(year) DO UPDATE SET last=MAX(last,excluded.last)',(year,number))
    else:
        c.execute('INSERT INTO document_reference_sequence VALUES(?,?,?) ON CONFLICT(prefix,year) DO UPDATE SET last=MAX(last,excluded.last)',(prefix,year,number))

def seed_reference_ledger(c):
    if c.execute("SELECT 1 FROM app_metadata WHERE key='typed_reference_ledger_v1'").fetchone():return
    for row in c.execute('SELECT r.cells,c.mappings FROM records r JOIN collections c ON c.id=r.collection_id').fetchall():
        cells,mapping=json.loads(row['cells']),json.loads(row['mappings'])
        observe_reference(c,cells.get(mapping.get('reference'),''))
    c.execute("INSERT INTO app_metadata VALUES('typed_reference_ledger_v1',?)",(now(),))

def next_reference(c, prefix='MEMO'):
    prefix=str(prefix or 'MEMO').upper()
    if not re.fullmatch(r'[A-Z]+(?:-[A-Z]+)*',prefix):raise ValueError('Choose a valid document reference code.')
    year=datetime.now().year
    while True:
        if prefix=='MEMO':
            row=c.execute('INSERT INTO memo_reference_sequence(year,last) VALUES(?,1) ON CONFLICT(year) DO UPDATE SET last=last+1 RETURNING last',(year,)).fetchone()
        else:
            row=c.execute('INSERT INTO document_reference_sequence VALUES(?,?,1) ON CONFLICT(prefix,year) DO UPDATE SET last=last+1 RETURNING last',(prefix,year)).fetchone()
        if row['last']>99999:raise ValueError('The five-digit '+prefix+' reference sequence is full for this year. Contact the administrator.')
        reference=f"RO1-{prefix}-{year}-{row['last']:05d}"
        if c.execute('SELECT 1 FROM reference_ledger WHERE reference=?',(reference,)).fetchone():continue
        # Keep compatibility with old workspaces whose canonical records were inserted directly.
        if c.execute("SELECT 1 FROM records WHERE json_extract(cells, '$.\"Ref. No.\"')=? LIMIT 1",(reference,)).fetchone():continue
        observe_reference(c,reference)
        return reference

def migrate_columns(c):
    if c.execute("SELECT value FROM app_metadata WHERE key='canonical_columns_v4'").fetchone():
        return
    for collection in c.execute("SELECT * FROM collections").fetchall():
        records = c.execute("SELECT * FROM records WHERE collection_id=? ORDER BY rowid", (collection["id"],)).fetchall()
        columns = json.loads(collection["columns"])
        mappings = json.loads(collection["mappings"])
        old_cells = [json.loads(r["cells"]) for r in records]
        headers, normalized = normalize_table(columns, [[cells.get(h, "") for h in columns] for cells in old_cells], mappings)
        for record, cells in zip(records, normalized):
            if not cells["Ref. No."]:
                cells["Ref. No."] = next_reference(c)
            c.execute("UPDATE records SET cells=?,version=version+1 WHERE id=?", (json.dumps(cells),record["id"]))
        c.execute("UPDATE collections SET columns=?,mappings=? WHERE id=?",
                  (json.dumps(headers),json.dumps(automatic_mapping(headers)),collection["id"]))
    c.execute("INSERT INTO app_metadata VALUES('canonical_columns_v4','1')")

def migrate_source_names(c):
    if c.execute("SELECT 1 FROM app_metadata WHERE key='source_names_v5'").fetchone():
        return
    for collection in c.execute("SELECT id,name FROM collections").fetchall():
        if norm(collection["name"]) not in ("incomingdocument", "incomingdocuments"):
            continue
        source = c.execute("SELECT name FROM files WHERE collection_id=? AND kind='Original import' LIMIT 1", (collection["id"],)).fetchone()
        row = c.execute("SELECT cells FROM records WHERE collection_id=? ORDER BY rowid LIMIT 1", (collection["id"],)).fetchone()
        title = source["name"] if source else (json.loads(row["cells"]).get("Subject") if row else "")
        c.execute("UPDATE collections SET name=? WHERE id=?", ((title or "Registered documents")[:200],collection["id"]))
    c.execute("INSERT INTO app_metadata VALUES('source_names_v5','1')")

def mov_entries(text, files):
    entries = []
    for line in str(text or "").splitlines():
        if not line.strip():
            continue
        urls = re.findall(r"https?://[^\s\]<>]+", line)
        if urls:
            for url in urls:
                entries.append({"name":line.strip() if line.strip() != url else url, "url":url, "type":"link"})
        else:
            entries.append({"name":line.strip(), "url":"", "type":"note"})
    entries.extend({"name":f["name"], "url":"/api/file/" + f["id"], "type":"file"} for f in files)
    return list({(entry["name"],entry["url"]):entry for entry in entries}.values())

def export_value(record, column):
    if column in ("MOV 1", "MOV 2"):
        return "\n".join(entry["name"] + (" ["+entry["url"]+"]" if entry["type"] == "link" and entry["url"] not in entry["name"] else "")
                         for entry in record["movs"][column])
    return record["cells"].get(column, "")

def unique_headers(values):
    result = []
    for index, value in enumerate(values):
        label = value_text(value).strip() or "Column " + str(index + 1)
        candidate, suffix = label, 2
        while candidate in result:
            candidate = label + " (" + str(suffix) + ")"
            suffix += 1
        result.append(candidate)
    return result

def parse_file(filename, raw, header_override=None, preserve_layout=False):
    suffix = Path(filename).suffix.lower()
    datasets, warnings = [], []
    if suffix == ".xlsx":
        import openpyxl
        workbook = openpyxl.load_workbook(io.BytesIO(raw), data_only=False)
        values_book = openpyxl.load_workbook(io.BytesIO(raw), data_only=True)
        for sheet in workbook:
            merged_labels = {}
            for area in sheet.merged_cells.ranges:
                if area.min_row == area.max_row:
                    label = sheet.cell(area.min_row, area.min_col).value
                    for column in range(area.min_col, area.max_col+1):
                        merged_labels[(area.min_row,column)] = label
            data = []
            for row in sheet:
                values = []
                for cell in row:
                    value = values_book[sheet.title][cell.coordinate].value if cell.data_type == "f" else cell.value
                    if value is None and (cell.row,cell.column) in merged_labels:
                        value = merged_labels[(cell.row,cell.column)]
                    if value is None and cell.data_type == "f":
                        value = ""
                    if cell.hyperlink and cell.hyperlink.target:
                        value = str(value or "") + " [" + cell.hyperlink.target + "]"
                    values.append(value_text(value))
                data.append(values)
            if any(any(v for v in row) for row in data):
                override = header_override.get(sheet.title) if isinstance(header_override, dict) else header_override
                datasets.append(source_dataset(sheet.title, data) or table_dataset(sheet.title, data, override))
    elif suffix == ".csv":
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252")
        try:
            dialect = csv.Sniffer().sniff(text[:8192], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        datasets.append(table_dataset(filename, list(csv.reader(io.StringIO(text), dialect)), header_override))
    elif suffix == ".pdf":
        import pdfplumber
        with pdfplumber.open(io.BytesIO(raw)) as pdf:
            for page_number, page in enumerate(pdf.pages, 1):
                tables = page.extract_tables()
                if tables:
                    for index, table in enumerate(tables, 1):
                        datasets.append(table_dataset(f"Page {page_number} table {index}", table, header_override))
                else:
                    text = page.extract_text() or ""
                    datasets.append({"name": f"Page {page_number}", "columns": ["Page", "Extracted text"],
                                     "rows": [[str(page_number), text or "Scanned page — review the original PDF and encode details manually."]]})
                    if not text:
                        warnings.append(f"Page {page_number} is scanned. Automatic OCR is unavailable in this package.")
        warnings.append("PDF table detection depends on layout. Review the preview and column mapping before importing.")
    elif suffix == ".docx":
        from docx import Document
        document = Document(io.BytesIO(raw))
        for index, table in enumerate(document.tables, 1):
            datasets.append(table_dataset(f"Table {index}", [[c.text for c in row.cells] for row in table.rows], header_override))
        paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
        if paragraphs:
            datasets.append({"name": "Document text", "columns": ["Paragraph", "Extracted text"],
                             "rows": [[str(i + 1), p] for i, p in enumerate(paragraphs)]})
    elif suffix == ".txt":
        datasets.append({"name": filename, "columns": ["Line", "Extracted text"],
                         "rows": [[str(i + 1), t] for i, t in enumerate(raw.decode("utf-8-sig").splitlines()) if t.strip()]})
    else:
        datasets.append({"name": filename, "columns": ["File name", "Subject", "Assigned to", "Status"],
                         "rows": [[filename, Path(filename).stem, "", "For Routing"]]})
        warnings.append("This file is retained as an attachment. Its internal layout is not parsed.")
    for dataset in datasets:
        if dataset.get('preserve_source'):
            continue
        if preserve_layout and suffix in ('.xlsx','.csv'):
            dataset['mappings']={**automatic_mapping(dataset['columns']),**source_mapping(dataset['columns'])}
            continue
        headers, cells = normalize_table(dataset["columns"], dataset["rows"])
        for index, row in enumerate(cells, 1):
            if not row["Subject"]:
                row["Subject"] = Path(filename).stem + " - " + dataset["name"] + (" " + str(index) if len(cells)>1 else "")
        dataset["columns"] = headers
        dataset["rows"] = [[row.get(h, "") for h in headers] for row in cells]
        dataset["mappings"] = automatic_mapping(headers)
    if not datasets:
        raise ValueError("No readable content found.")
    if sum(len(d["rows"]) for d in datasets) > 10000:
        raise ValueError("Import up to 10,000 rows at a time.")
    return {"datasets": datasets, "warnings": warnings}

def table_dataset(name, data, override):
    if not data:
        return {"name": name, "columns": ["Column 1"], "rows": []}
    width = max(len(row) for row in data)
    data = [[value_text(x) for x in row] + [""] * (width - len(row)) for row in data]
    occupied = [i for i in range(width) if any(row[i] for row in data)]
    if not occupied:
        return {"name": name, "columns": ["Column 1"], "rows": []}
    first, last = occupied[0], occupied[-1] + 1
    if override is not None:
        header = int(override) - 1
        if header < 0 or header >= len(data):
            raise ValueError("Header row is outside the file.")
    else:
        scores = [sum(norm(v) in ALIASES or "actiontaken" in norm(v) or norm(v).startswith("mov") for v in row) for row in data[:60]]
        header = max(range(len(scores)), key=scores.__getitem__) if max(scores, default=0) >= 2 else next((i for i, r in enumerate(data) if any(r)), 0)
    columns = unique_headers(data[header][first:last])
    return {"name": name, "columns": columns, "header_row": header + 1,
            "rows": [row[first:last] for row in data[header + 1:] if any(row[first:last])]}

def event(c, rid, user, message, route=None):
    c.execute("INSERT INTO events(record_id,at,actor,message,route) VALUES(?,?,?,?,?)",
              (rid, now(), user["name"] + " (" + user["username"] + " / " + user["department"] + ")", message, json.dumps(route) if route else None))

def multipart_form(content_type, raw):
    """Parse form headers without interpreting a file's internal MIME structure.

    BytesParser on the complete form recursively parses message/rfc822 uploads
    and returns no decoded byte payload. Split only the actual form boundaries
    so email originals and binary documents are stored byte for byte.
    """
    envelope=BytesParser(policy=default).parsebytes(("Content-Type: "+content_type+"\r\n\r\n").encode(),headersonly=True)
    boundary=envelope.get_boundary()
    if not boundary or len(boundary)>200:
        raise ValueError("Invalid upload form.")
    markers=list(re.finditer(rb"(?:\A|\r\n)--"+re.escape(boundary.encode('ascii'))+rb"(--)?(?:\r\n|\Z)",raw))
    if len(markers)<2 or not markers[-1].group(1):
        raise ValueError("The upload is incomplete. Choose the file again.")
    body={}
    for start,end in zip(markers,markers[1:]):
        part=raw[start.end():end.start()]
        headers,separator,payload=part.partition(b"\r\n\r\n")
        if not separator:
            raise ValueError("Invalid upload part.")
        message=BytesParser(policy=default).parsebytes(headers+b"\r\n\r\n",headersonly=True)
        name=message.get_param("name",header="content-disposition")
        if not name:
            continue
        filename=message.get_filename()
        if filename is not None:
            from intake import safe_name
            body[name]={"name":safe_name(filename),"data":payload}
        else:
            charset=message.get_content_charset() or 'utf-8'
            try:
                body[name]=payload.decode(charset,errors='replace')
            except LookupError:
                body[name]=payload.decode('utf-8',errors='replace')
    return body

def clean_drafts():
    for folder in DRAFTS.iterdir():
        if folder.is_dir() and re.fullmatch(r"[0-9a-f]{32}", folder.name) and time.time()-folder.stat().st_mtime>86400:
            shutil.rmtree(folder, ignore_errors=True)

def read_draft(token, user):
    if not isinstance(token,str) or not re.fullmatch(r"[0-9a-f]{32}",token):
        raise ValueError("Choose a valid source file.")
    folder=DRAFTS/token
    if not (folder/"metadata.json").is_file() or time.time()-folder.stat().st_mtime>86400:
        raise ValueError("This source preview has expired. Import the file again.")
    metadata=json.loads((folder/"metadata.json").read_text(encoding="utf-8"))
    if metadata["owner"]!=user["id"]:
        raise PermissionError("This source file belongs to another account.")
    return folder,metadata

def source_summary(info):
    return {key:info.get(key,"") for key in ("filename","type","sender","sent","sheet","row","attachment_count")}

def attach_draft_source(c,user,rid,body):
    token=body.get('source_token')
    if not token:return
    folder,metadata=read_draft(token,user)
    index=int(body.get('source_row',0))
    if index<0 or index>=len(metadata['candidates']):raise ValueError('Choose a source row.')
    candidate=metadata['candidates'][index]
    source={**metadata['info'],'source_reference':candidate.get('source_reference',''),
        'sheet':candidate.get('sheet',''),'row':candidate.get('row',''),'attachment_count':len(metadata['attachments'])}
    entries=[{'path':'original','name':source['filename'],'kind':'Source document'}]+metadata['attachments']
    for entry in entries:
        fid=uuid.uuid4().hex;shutil.copyfile(folder/entry['path'],FILES/fid)
        c.execute('INSERT INTO files(id,record_id,name,path,kind,slot) VALUES(?,?,?,?,?,?)',
            (fid,rid,entry['name'],fid,entry.get('kind','Email attachment'),1))
    c.execute('INSERT INTO record_sources VALUES(?,?)',(rid,json.dumps(source)))
    c.execute('INSERT INTO document_drafts VALUES(?,?,?)',(token,user['id'],rid))
    event(c,rid,user,'Registered from '+source['filename'])

def prepare_record_batch(c, deleted=None, collection=None, record_ids=None):
    """Request-local snapshot: constant query count, no cross-user or stale global cache."""
    if not c.in_transaction:c.execute('BEGIN')
    batch={'rows':{},'files':{},'sources':{},'versions':{},'users':{},'schemas':{},'departments':department_catalog(c)}
    clause='';params=[]
    if deleted is not None:clause=' WHERE r.deleted_at IS '+('NOT NULL' if deleted else 'NULL')
    if collection is not None:clause+=(' AND ' if clause else ' WHERE ')+'r.collection_id=?';params.append(collection)
    scoped_ids=list(dict.fromkeys(record_ids)) if record_ids is not None else None
    if scoped_ids is not None:
        clause+=(' AND ' if clause else ' WHERE ')+('r.id IN ('+','.join('?' for _ in scoped_ids)+')' if scoped_ids else '0')
        params.extend(scoped_ids)
    related_where=(' WHERE record_id IN ('+','.join('?' for _ in scoped_ids)+')') if scoped_ids else (' WHERE 0' if scoped_ids is not None else '')
    related_params=scoped_ids or []
    for row in c.execute('SELECT r.*,c.columns,c.mappings,c.name collection_name,c.register_key FROM records r JOIN collections c ON c.id=r.collection_id'+clause,params):
        batch['rows'][row['id']]=dict(row)
        if row['collection_id'] not in batch['schemas']:batch['schemas'][row['collection_id']]={key:json.loads(row[key]) for key in ('columns','mappings')}
        batch['versions'].setdefault(row['collection_id'],[]).append((row['id'],row['version'],row['deleted_at']))
    for row in c.execute('SELECT id,record_id,name,kind,slot FROM files'+(related_where or ' WHERE record_id IS NOT NULL'),related_params):
        if row['record_id'] in batch['rows']:batch['files'].setdefault(row['record_id'],[]).append(dict(row))
    for row in c.execute('SELECT record_id,info FROM record_sources'+related_where,related_params):
        if row['record_id'] in batch['rows']:batch['sources'][row['record_id']]=source_summary(json.loads(row['info']))
    for row in c.execute('SELECT id,name,username,department,active,archived_at FROM users'):
        batch['users'][row['id']]=dict(row)
    for table in ('acknowledgements','department_acknowledgements','division_member_acknowledgements'):
        batch[table]={}
        for row in c.execute('SELECT a.*,u.name FROM '+table+' a JOIN users u ON u.id=a.user_id'+related_where.replace('record_id','a.record_id'),related_params):
            key=(row['record_id'],row['routing_revision'],row['department'].upper()) if table=='department_acknowledgements' else (row['record_id'],row['routing_revision'],row['user_id'])
            if table=='division_member_acknowledgements':key+=(row['department'].upper(),)
            batch[table][key]={'at':row['at'],'name':row['name']}
    c.record_batch=batch
    return batch

def get_record(c, rid):
    batch=getattr(c,"record_batch",None)
    row = batch["rows"].get(rid) if batch else c.execute("SELECT r.*,c.columns,c.mappings,c.name collection_name,c.register_key FROM records r JOIN collections c ON c.id=r.collection_id WHERE r.id=?", (rid,)).fetchone()
    if not row:
        raise ValueError("Record not found.")
    result = dict(row)
    for key in ["cells", "columns", "mappings"]:
        result[key] = batch['schemas'][result['collection_id']][key] if batch and key!='cells' else json.loads(result[key])
    record_files = batch["files"].get(rid,[]) if batch else [dict(f) for f in c.execute("SELECT id,name,kind,slot FROM files WHERE record_id=?", (rid,))]
    result["movs"] = {column:mov_entries(result["cells"].get(column, ""),
                        [f for f in record_files if f["kind"].upper().startswith("MOV") and f["slot"] == slot])
                      for slot,column in [(1,"MOV 1"),(2,"MOV 2")]}
    for column in result['columns']:
        if column not in result['movs'] and re.fullmatch(r'(movs?[12]?|repliedmovs|meansofverification[12]?)',norm(column)):
            result['movs'][column]=mov_entries(result['cells'].get(column,''),[])
    if batch:
        result['source']=batch['sources'].get(rid)
        catalog=batch['departments'];staff=batch['users'].get(result['assigned_user_id'])
    else:
        source=c.execute("SELECT info FROM record_sources WHERE record_id=?",(rid,)).fetchone()
        result['source']=source_summary(json.loads(source['info'])) if source else None
        catalog=department_catalog(c)
        staff=c.execute("SELECT id,name,username,department,active,archived_at FROM users WHERE id=?",(result['assigned_user_id'],)).fetchone()
    result['departments']=assigned_departments(result['cells'].get(result['mappings'].get('assigned'),''),catalog)
    result["assigned_staff"] = dict(staff) if staff else None
    result["assignments"] = json.loads(result["assignments"]) if result["assignments"] is not None else [
        {"division":code,"user_ids":[result["assigned_user_id"]] if result["assigned_user_id"] is not None else []}
        for code in result["departments"]]
    result['pending_assignments'] = json.loads(result['pending_assignments'])
    result['departments'] = list(dict.fromkeys(group['division'] for group in result['assignments']))
    result['needs_classification'] = bool(result['pending_assignments']) or not result['assignments']
    result["assigned_user_ids"] = list(dict.fromkeys(uid for group in result["assignments"] for uid in group["user_ids"]))
    result["shared_divisions"] = [group["division"] for group in result["assignments"] if not group["user_ids"]]
    result["is_inter_division"] = len({group["division"] for group in result["assignments"]}) > 1
    result["assigned_personnel"] = [dict(member) for uid in result["assigned_user_ids"]
        if (member := (batch["users"].get(uid) if batch else c.execute("SELECT id,name,username,department,active,archived_at FROM users WHERE id=?",(uid,)).fetchone()))]

    result['register_key'] = result.get('register_override') or result['register_key']
    template = definition(result['register_key'])
    result['register_kind'] = template['kind'] if template else 'external'
    result['worksheet_name'] = template['name'] if template else result['collection_name']
    result['preserve_source'] = bool(template)
    result['is_travel'] = bool(template and template['travel'])
    travel = re.search(r'(20\d{2})-(\d{2})-(\d+)', result['cells'].get(result['mappings'].get('subject'),'')) if result['is_travel'] else None
    result['travel_month'] = travel[1]+'-'+travel[2] if travel else ''
    result["year"] = record_year(result)
    result["routed_date"] = record_date(result)
    result['date_values'] = {h:normalized_date(value) for h,value in result['cells'].items()
        if any(word in norm(h) for word in ('date','deadline','hardcopyrouted'))}
    result['sort_date'] = (result.get('travel_month')+'-01' if result.get('travel_month') else result['routed_date']) or '9999-12-31'
    return result

def record_year(record):
    """Use the register-reference year, then routed date, then registration year."""
    cells, mapping = record["cells"], record["mappings"]
    reference = cells.get(mapping.get("reference"), "")
    match = re.search(r"\bRO1-(?:[A-Z]+(?:-[A-Z]+)*-)?((?:19|20|21)\d{2})-", reference, re.I)
    if match:
        return match[1]
    for value in (record.get("travel_month", ""), cells.get(mapping.get("hard"), ""), record["created"]):
        match = re.search(r"\b((?:19|20|21)\d{2})\b", value)
        if match:
            return match[1]
    return ""

def record_date(record):
    """Calendar date for exact-day filtering; keep the source's local date."""
    value = str(record["cells"].get(record["mappings"].get("hard"), "") or "").strip()
    if not value:
        value = str(record["created"])
    return normalized_date(value)

def normalized_date(value):
    value=str(value or '').strip()
    if not value:return ''
    try:
        return date.fromisoformat(value[:10]).isoformat()
    except ValueError:
        pass
    for pattern in ("%m/%d/%Y", "%m/%d/%y", "%B %d, %Y", "%b %d, %Y",
                    "%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y"):
        try:
            return DateParser.strptime(value, pattern).date().isoformat()
        except ValueError:
            continue
    return ""


def department_catalog(c):
    return {row["code"]:row["name"] for row in c.execute("SELECT code,name FROM departments WHERE archived_at IS NULL AND deleted_at IS NULL ORDER BY created,code")}

def reconcile_divisions(c, actor):
    """Exact, unambiguous matches only. A private route never becomes shared."""
    catalog = department_catalog(c)
    for row in c.execute("SELECT id FROM records WHERE pending_assignments<>'[]'").fetchall():
        record = get_record(c,row['id'])
        groups, pending = list(record['assignments']), []
        for held in record['pending_assignments']:
            aliases = {norm(held['division']), norm(held.get('name',''))} - {''}
            matches = [code for code,name in catalog.items() if aliases & {norm(code),norm(name)}]
            if len(matches) != 1:
                pending.append(held); continue
            code = matches[0]
            users = held['user_ids']
            valid = all(c.execute("""SELECT 1 FROM users WHERE id=? AND department=? COLLATE NOCASE
                AND active=1 AND archived_at IS NULL AND deleted_at IS NULL AND account_type='individual'""",
                (uid,code)).fetchone() for uid in users)
            existing = next((g for g in groups if g['division']==code),None)
            if not valid or (existing and existing['user_ids']!=users):
                pending.append(held); continue
            if not existing: groups.append({'division':code,'user_ids':users})
        if pending != record['pending_assignments']:
            c.execute('''UPDATE records SET assignments=?,assigned_user_id=?,pending_assignments=?,
                version=version+1,routing_revision=routing_revision+1 WHERE id=?''',
                (json.dumps(groups),legacy_assignee(groups),json.dumps(pending),record['id']))
            event(c,record['id'],actor,'Division assignments automatically classified by exact code/name match')

def change_division(c, actor, division, action):
    code = division['code']
    if action == 'archive':
        if division['archived_at']: raise ValueError('This division is already archived.')
        if code.upper() == actor['department'].upper():
            raise ValueError('Another administrator outside this division must archive it.')
        if c.execute("SELECT 1 FROM users WHERE department=? COLLATE NOCASE AND role='admin' AND active=1 AND archived_at IS NULL AND deleted_at IS NULL",(code,)).fetchone() and not c.execute(
            "SELECT 1 FROM users WHERE department<>? COLLATE NOCASE AND role='admin' AND active=1 AND archived_at IS NULL AND deleted_at IS NULL",(code,)).fetchone():
            raise ValueError('Keep at least one active administrator.')
        # Capture legacy routes while the division is still active, including deleted records.
        for row in c.execute('SELECT id FROM records').fetchall():
            record=get_record(c,row['id'])
            affected=[g for g in record['assignments'] if g['division'].upper()==code.upper()]
            if not affected: continue
            groups=[g for g in record['assignments'] if g not in affected]
            pending=record['pending_assignments']+[{**g,'name':division['name']} for g in affected]
            c.execute('''UPDATE records SET assignments=?,assigned_user_id=?,pending_assignments=?,
                version=version+1,routing_revision=routing_revision+1 WHERE id=?''',
                (json.dumps(groups),legacy_assignee(groups),json.dumps(pending),record['id']))
            event(c,record['id'],actor,'Division '+code+' archived; affected recipients moved to Needs Classification')
        stamp=now()
        for account in c.execute('SELECT * FROM users WHERE department=? COLLATE NOCASE AND archived_at IS NULL AND deleted_at IS NULL',(code,)).fetchall():
            c.execute('INSERT OR REPLACE INTO division_account_holds VALUES(?,?,?,?)',(code,account['id'],account['active'],stamp))
            c.execute('UPDATE users SET active=0,archived_at=?,recovery=NULL WHERE id=?',(stamp,account['id']))
            invalidate_sessions(account['id'])
        c.execute('UPDATE departments SET archived_at=?,version=version+1 WHERE code=?',(stamp,code))
    elif action == 'restore':
        if not division['archived_at']: raise ValueError('Archive this division first.')
        c.execute('UPDATE departments SET archived_at=NULL,version=version+1 WHERE code=?',(code,))
        for held in c.execute('SELECT * FROM division_account_holds WHERE code=?',(code,)).fetchall():
            c.execute('UPDATE users SET active=?,archived_at=NULL WHERE id=? AND archived_at=? AND deleted_at IS NULL',
                (held['was_active'],held['user_id'],held['archived_at']))
        c.execute('DELETE FROM division_account_holds WHERE code=?',(code,))
        reconcile_divisions(c,actor)
    elif action == 'purge':
        if not division['archived_at']: raise ValueError('Archive this division before permanently deleting it.')
        c.execute('UPDATE departments SET deleted_at=?,version=version+1 WHERE code=?',(now(),code))
        c.execute('DELETE FROM division_account_holds WHERE code=?',(code,))
    administration_event(c,actor,'Division '+{'archive':'archived','restore':'restored','purge':'permanently deleted'}[action],{'code':code,'name':division['name']})

def require_department(c, code):
    code = str(code).strip().upper()
    if code not in department_catalog(c):
        raise ValueError('Choose a registered division. Add new divisions in Account Management first.')
    return code

def receipt_state(c, user, record):
    batch=getattr(c,'record_batch',None)
    if batch:
        key=(record['id'],record['routing_revision']);uid=user['id'];department=user['department'].upper()
        shared=department in record['shared_divisions']
        personal=batch['division_member_acknowledgements'].get(key+(uid,department)) if shared else batch['acknowledgements'].get(key+(uid,))
        ack=batch['department_acknowledgements'].get(key+(department,)) if shared else personal
        eligible=may_edit(user) and (uid in record['assigned_user_ids'] or shared)
        record.update(acknowledged_at=ack['at'] if ack else None,acknowledged_by=ack['name'] if ack else None,
            personally_acknowledged_at=personal['at'] if personal else None,
            can_acknowledge=bool(eligible and not record['deleted_at'] and not personal and (record['is_inter_division'] or not ack)),
            is_new=bool(user['role']=='staff' and eligible and not record['deleted_at'] and not ack))
        return record
    personal = c.execute("""SELECT a.at,u.name FROM acknowledgements a JOIN users u ON u.id=a.user_id
        WHERE a.record_id=? AND a.user_id=? AND a.routing_revision=?""",
        (record["id"],user["id"],record["routing_revision"])).fetchone()
    eligible = may_edit(user) and (user["id"] in record["assigned_user_ids"] or user["department"].upper() in record["shared_divisions"])
    if user["department"].upper() in record.get("shared_divisions", record["departments"] if record["assigned_user_id"] is None else []):
        personal = c.execute("""SELECT a.at,u.name FROM division_member_acknowledgements a JOIN users u ON u.id=a.user_id
            WHERE a.record_id=? AND a.user_id=? AND a.routing_revision=? AND a.department=?""",
            (record["id"],user["id"],record["routing_revision"],user["department"].upper())).fetchone()
        ack = c.execute("""SELECT a.at,u.name FROM department_acknowledgements a JOIN users u ON u.id=a.user_id
            WHERE a.record_id=? AND a.department=? AND a.routing_revision=?""",
            (record["id"],user["department"].upper(),record["routing_revision"])).fetchone()
    else:
        ack = personal
    record["acknowledged_at"] = ack["at"] if ack else None
    record["acknowledged_by"] = ack["name"] if ack else None
    record["personally_acknowledged_at"] = personal["at"] if personal else None
    record["can_acknowledge"] = eligible and not record["deleted_at"] and not personal and (record["is_inter_division"] or not ack)
    record["is_new"] = user["role"] == "staff" and eligible and not record["deleted_at"] and not ack
    return record

def routing_receipts(c, record):
    """Current routing-revision receipts for authorized overseeing accounts."""
    people = {row["user_id"]:dict(row) for row in c.execute("""SELECT a.user_id,u.name,a.at
        FROM acknowledgements a JOIN users u ON u.id=a.user_id
        WHERE a.record_id=? AND a.routing_revision=? ORDER BY a.at,a.user_id""",
        (record["id"],record["routing_revision"]))}
    shared = {row["department"]:dict(row) for row in c.execute("""SELECT a.department,a.user_id,u.name,a.at
        FROM department_acknowledgements a JOIN users u ON u.id=a.user_id
        WHERE a.record_id=? AND a.routing_revision=?""", (record["id"],record["routing_revision"]))}
    members = {person["id"]:person for person in record["assigned_personnel"]}
    result = []
    for group in record["assignments"]:
        division = group["division"]
        if group["user_ids"]:
            for uid in group["user_ids"]:
                person = members.get(uid)
                receipt = people.get(uid)
                result.append({"division":division,"recipient":person["name"] if person else "Former personnel",
                    "user_id":uid,"scope":"individual","at":receipt["at"] if receipt else None,
                    "acknowledged_by":receipt["name"] if receipt else None})
        else:
            receipt = shared.get(division)
            # Include each member who acknowledged, not just the first person
            # whose receipt cleared the division-wide New badge.
            division_members = []
            # Store the division at acknowledgement time so later staff transfers
            # cannot move an old receipt into a different division's progress.
            for row in c.execute("""SELECT a.user_id,u.name,a.at FROM division_member_acknowledgements a
                JOIN users u ON u.id=a.user_id WHERE a.record_id=? AND a.routing_revision=?
                AND a.department=? ORDER BY a.at,a.user_id""", (record["id"],record["routing_revision"],division)):
                division_members.append(dict(row))
            if receipt and not any(p["user_id"] == receipt["user_id"] for p in division_members):
                division_members.insert(0,{key:receipt[key] for key in ("user_id","name","at")})
            result.append({"division":division,"recipient":"Division inbox","user_id":None,"scope":"division",
                "at":receipt["at"] if receipt else None,"acknowledged_by":receipt["name"] if receipt else None,
                "members":division_members})
    return result

def assigned_departments(value, catalog):
    result = []
    for code, name in catalog.items():
        aliases = [code, name] + (["OPERATIONS"] if code == "OPS" else [])
        if any(re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", str(value), re.I) for alias in aliases):
            result.append(code)
    return result

def assignment_staff(c, body, departments, previous=None):
    """Validate staff membership on the host, including requests made outside the UI."""
    value = body.get("assigned_user_id", previous)
    if value in (None, ""):
        return None
    if isinstance(value, bool) or not str(value).isdigit():
        raise ValueError("Choose a valid staff account.")
    staff = c.execute("SELECT * FROM users WHERE id=?", (int(value),)).fetchone()
    # Retain an existing historical assignment, even if the account was retired.
    if previous == int(value) and staff and staff["department"].upper() in departments:
        return int(value)
    if not staff or not staff["active"] or staff["archived_at"] or staff["deleted_at"] or staff["account_type"] != "individual" or staff["role"] == "viewer":
        raise ValueError("Choose an active staff account.")
    if len(departments) != 1 or staff["department"].upper() != departments[0]:
        raise ValueError('The selected staff member must belong to the selected division.')
    return int(value)

def validated_assignments(c, body, assigned, previous=None):
    """Normalize recipients and validate every personnel/division pair atomically."""
    if "assignments" not in body:
        codes = assigned_departments(assigned, department_catalog(c))
        staff = assignment_staff(c, body, codes, (previous or {}).get("assigned_user_id"))
        return [{"division":code,"user_ids":[staff] if staff is not None else []} for code in codes]
    groups = body["assignments"]
    if not isinstance(groups,list) or len(groups)>50:
        raise ValueError("Choose up to 50 divisions.")
    result, seen, total = [], set(), 0
    old = {(g["division"],uid) for g in (previous or {}).get("assignments",[]) for uid in g["user_ids"]}
    for group in groups:
        if not isinstance(group,dict) or set(group)!={"division","user_ids"}:
            raise ValueError("Choose a division and its personnel.")
        code = require_department(c,group["division"])
        users = group["user_ids"]
        if code in seen or not isinstance(users,list) or len(users)>200:
            raise ValueError("Use each division once and choose valid personnel.")
        seen.add(code); ids=[]
        for value in users:
            if isinstance(value,bool) or not str(value).isdigit() or int(value) in ids:
                raise ValueError("Choose valid, distinct personnel accounts.")
            uid=int(value)
            staff=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
            if not staff or staff["department"].upper()!=code:
                raise ValueError("Each selected person must belong to that division.")
            if (code,uid) not in old and (not staff["active"] or staff["archived_at"] or staff["deleted_at"] or staff["account_type"]!='individual' or staff["role"]=='viewer'):
                raise ValueError("Choose active individual personnel accounts.")
            ids.append(uid)
        total+=len(ids) or 1
        if total>200: raise ValueError("Choose up to 200 routing recipients.")
        result.append({"division":code,"user_ids":ids})
    return result

def legacy_assignee(groups):
    return groups[0]["user_ids"][0] if len(groups)==1 and len(groups[0]["user_ids"])==1 else None

def recipient_destinations(record):
    names={person["id"]:person["name"] for person in record.get("assigned_personnel",[])}
    return [group["division"]+(" — "+names.get(uid,"Retired personnel account") if uid is not None else "")
        for group in record.get("assignments",[]) for uid in (group["user_ids"] or [None])] or [record["cells"].get(record["mappings"].get("assigned"),"")]

def canonical_status(value):
    value = str(value).strip()
    choices = {"forrouting":"For routing", "routed":"For routing", "received":"Received",
               "pending":"Pending", "ongoing":"Ongoing", "completed":"Completed",
               "forcomment":"For Comment", "forsignature":"For Signature",
               "forcommentrecommendation":"For Comment", "signatureinitial":"For Signature"}
    return choices.get(norm(value), value or "For routing")

class StaleSelectionError(ValueError):
    """A selected record was changed or removed after the list was loaded."""

def batch_records(c, user, items, deleted):
    if not isinstance(items, list) or not 1 <= len(items) <= 10000:
        raise ValueError("Select between 1 and 10,000 documents.")
    if len(items)>100:prepare_record_batch(c)
    records, seen = [], set()
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or item["id"] in seen:
            raise ValueError("The selection contains invalid or duplicate documents.")
        record = get_record(c, item["id"])
        if bool(record["deleted_at"]) != deleted or item.get("version") != record["version"]:
            raise StaleSelectionError("A selected document changed. Refresh and select again. No documents were changed.")
        if not department_access(user, record):
            raise PermissionError("One of the selected documents is outside your access.")
        records.append(record)
        seen.add(record["id"])
    return records

def collection_revision(c, cid):
    batch=getattr(c,"record_batch",None)
    if batch:return hashlib.sha256(json.dumps(sorted(batch["versions"].get(cid,[]))).encode()).hexdigest()
    versions = [(row["id"], row["version"], row["deleted_at"]) for row in c.execute(
        "SELECT id,version,deleted_at FROM records WHERE collection_id=? ORDER BY id", (cid,))]
    return hashlib.sha256(json.dumps(versions).encode()).hexdigest()

def may_edit(user):
    return user["role"] in ("admin", "records", "staff")

def role_editor(user):
    return user["role"] in ("admin", "records")

def can_oversee(user):
    return role_editor(user) or user["department"].upper() == "ORD"

def department_access(user, record):
    if can_oversee(user):
        return True
    return user["id"] in record.get("assigned_user_ids", [record["assigned_user_id"]]) or user["department"].upper() in record.get(
        "shared_divisions", record["departments"] if record["assigned_user_id"] is None else [])

# Dashboard uses a lean snapshot: no attachment, source, full-history, or deleted
# record hydration. Only aggregate counts and bounded, authorized previews leave
# the server. The document register and its original filtering remain unchanged.
DASHBOARD_METRICS = ("received", "registered", "forwarded", "acknowledged", "updated", "completed")
OFFICE_TZ = timezone(timedelta(hours=8))

def dashboard_event(message):
    if message == "Document Registered": return "registered"
    if message == "Routed record": return "forwarded"
    if message == "Document acknowledged" or message.startswith(("Document acknowledged for ", "Individual acknowledgement recorded (")): return "acknowledged"
    if message == "Updated record": return "updated"
    if message == "Document completed": return "completed"
    if message.startswith("Imported from "): return "imported"
    if message.startswith(("Register classification: ", "Division assignments automatically classified")): return "classified"
    return None

def dashboard_snapshot(c, user, day="", year="", metric="", page=1):
    today = datetime.now(OFFICE_TZ).date()
    selected = date.fromisoformat(day) if day else today
    if year and not re.fullmatch(r"\d{4}",year): raise ValueError("Invalid year.")
    if page < 1: raise ValueError("Invalid page.")
    if not c.in_transaction: c.execute("BEGIN")
    catalog = department_catalog(c)
    schemas = {}
    # Scope from the same legacy/explicit assignment rules as get_record.
    personal = set(tuple(row) for row in c.execute("SELECT record_id,routing_revision,user_id FROM acknowledgements"))
    shared = set(tuple(row) for row in c.execute("SELECT record_id,routing_revision,UPPER(department) FROM department_acknowledgements"))
    summaries = {key:set() for key in DASHBOARD_METRICS}
    action_keys = ("classification","routing","unacknowledged","deadlines") if role_editor(user) else (
        ("my_unacknowledged","followups","deadlines") if user["role"]=="staff" else ("deadlines",))
    actions = {key:set() for key in action_keys}
    result = dict(day=selected.isoformat(), today=today.isoformat(), years=[], total=0, classification=0,
                  kinds={}, registers={}, divisions={}, unclassified_divisions=[], inboxes={}, metrics={}, actions={}, recent=[])
    records, years, unknown_divisions, activity_scope = {}, set(), set(), set()
    inboxes = {key:dict(total=0,new=0,pending=0,completed=0,rows=[]) for key in ("personal","department","interdivision")}
    # Stream the narrow projection instead of materializing full records.
    for row in c.execute("""SELECT r.id,r.collection_id,r.cells,r.created,r.assigned_user_id,
        r.assignments,r.pending_assignments,r.routing_revision,r.internal_direction,r.register_override,
        c.register_key,c.name collection_name,c.mappings
        FROM records r JOIN collections c ON c.id=r.collection_id
        WHERE r.deleted_at IS NULL ORDER BY r.created DESC,r.id DESC"""):
        r=dict(row); cells=json.loads(r["cells"]); r["cells"]=cells
        if r["collection_id"] not in schemas: schemas[r["collection_id"]]=json.loads(r["mappings"])
        mapping=schemas[r["collection_id"]]; r["mappings"]=mapping
        get=lambda key: str(cells.get(mapping.get(key),"") or "").strip()
        groups=json.loads(r["assignments"]) if r["assignments"] is not None else [
            {"division":code,"user_ids":[r["assigned_user_id"]] if r["assigned_user_id"] is not None else []}
            for code in assigned_departments(get("assigned"),catalog)]
        r["departments"]=list(dict.fromkeys(g["division"] for g in groups))
        r["assigned_user_ids"]=list(dict.fromkeys(uid for g in groups for uid in g["user_ids"]))
        r["shared_divisions"]=[g["division"] for g in groups if not g["user_ids"]]
        if not department_access(user,r): continue
        r["register_key"]=r["register_override"] or r["register_key"]
        template=definition(r["register_key"])
        kind=template["kind"] if template else "external"
        direction=r["internal_direction"] or "unclassified"
        travel=re.search(r"(20\d{2})-(\d{2})-(\d+)",get("subject")) if template and template["travel"] else None
        r["travel_month"]=travel[1]+"-"+travel[2] if travel else ""
        record_year_value=record_year(r)
        if record_year_value: years.add(record_year_value)
        in_period=(not year or year==record_year_value) and (not day or record_date(r)==day)
        status=("" if template and not get("status") else canonical_status(get("status")))
        pending=bool(json.loads(r["pending_assignments"]))
        unknown=r["register_key"]=="internal-1" and not r["internal_direction"]
        needs_classification=pending or not groups or unknown
        key=(r["id"],r["routing_revision"]); dept=user["department"].upper()
        mine=user["id"] in r["assigned_user_ids"]
        division=dept in r["shared_divisions"]
        new=(mine or division) and not ((key+(dept,) in shared) if division else (key+(user["id"],) in personal))
        deadline=min((d for h,v in cells.items() if norm(h) in ("deadline","duedate","datesdue","targetdate") and (d:=normalized_date(v))),default="")
        # A routed date is not evidence of physical receipt. Do not guess blank dates.
        received=next((d for h,v in cells.items() if norm(h)=="datereceived" and (d:=normalized_date(v))),"")
        subject=get("subject") or "Untitled document"
        item=dict(id=r["id"],subject=subject,reference=get("reference") or r["id"][:8].upper(),
                  kind=kind.title(),worksheet=template["name"] if template else r["collection_name"],
                  direction=direction.title() if r["register_key"]=="internal-1" else "",
                  status=status,deadline=deadline,is_new=bool(new and user["role"]=="staff"))
        rid=r["id"]; records[rid]=item
        if unknown:
            unknown_divisions.update(r["departments"]); unknown_divisions.add("")
        if needs_classification: result["classification"]+=1
        if in_period:
            result["total"]+=1
            def inc(bucket,k): bucket[k]=bucket.get(k,0)+1
            inc(result["kinds"],kind)
            inc(result["registers"],r["register_key"] or "")
            if r["register_key"]=="internal-1": inc(result["registers"],"internal-1:"+direction)
            for group in r["departments"] or ["__unassigned__"]: inc(result["divisions"],group)
            if user["role"]=="staff":
                for name,belongs in (("personal",mine),("department",division),("interdivision",len(r["departments"])>1)):
                    if belongs:
                        bucket=inboxes[name]; bucket["total"]+=1
                        bucket["new"]+=int(new);bucket["pending"]+=int(status=="Pending");bucket["completed"]+=int(status=="Completed")
                        if len(bucket["rows"])<5: bucket["rows"].append(item)
        if user["role"]!="staff" or mine or division:
            activity_scope.add(rid)
            if received==selected.isoformat(): summaries["received"].add(rid)
        if role_editor(user):
            if status!="Completed" and (pending or unknown or (not groups and not (get("status") and status=="For routing"))): actions["classification"].add(rid)
            if not pending and not unknown and not groups and get("status") and status=="For routing":
                actions["routing"].add(rid)
            if status!="Completed" and any(
                any(key+(uid,) not in personal for uid in g["user_ids"]) if g["user_ids"]
                else key+(g["division"].upper(),) not in shared for g in groups):
                actions["unacknowledged"].add(rid)
        elif user["role"]=="staff":
            if new and status!="Completed": actions["my_unacknowledged"].add(rid)
            if (mine or division) and status in ("Pending","Ongoing","For Comment","For Signature"):
                actions["followups"].add(rid)
        if deadline and deadline<=(today+timedelta(days=7)).isoformat() and status!="Completed" and (user["role"]!="staff" or mine or division):
            actions["deadlines"].add(rid)
    # Office calendar day, including offset-bearing historic timestamps.
    for row in c.execute("SELECT record_id,at,message FROM events WHERE date(at,'+8 hours')=? ORDER BY id DESC",(selected.isoformat(),)):
        rid=row["record_id"]; event_type=dashboard_event(row["message"])
        if rid not in activity_scope or not event_type: continue
        if event_type in summaries: summaries[event_type].add(rid)
        if len(result["recent"])<10:
            result["recent"].append(dict(records[rid],activity=event_type,at=row["at"]))
    result.update(years=sorted(years),unclassified_divisions=sorted(unknown_divisions),inboxes=inboxes,
                  metrics={k:len(v) for k,v in summaries.items()},actions={k:len(v) for k,v in actions.items()})
    if metric:
        matches={**summaries,**actions}
        if metric not in matches: raise ValueError("Unknown or unavailable dashboard group.")
        ids=matches[metric]
        # Keep count and rows in the same request snapshot; stable order and bounded page.
        ordered=[r for rid,r in records.items() if rid in ids]
        if metric=="deadlines": ordered.sort(key=lambda r:(r["deadline"],r["id"]))
        return dict(day=result["day"],total=len(ordered),page=page,page_size=25,rows=ordered[(page-1)*25:page*25])
    return result


PRINT_LOCK = threading.Lock()

def filled_docx(record, events):
    """Fill the official template; center rows and paginate without shrinking text."""
    from routing import combined_sheet, printed_date
    cells,mapping=record["cells"],record["mappings"]
    routes=[json.loads(entry["route"]) for entry in events if entry["route"]]
    if not routes:
        routes=[{"from":"ORD","to":cells.get(mapping.get("assigned"),""),
                 "date":cells.get(mapping.get("hard"),""),"time":""}]
    expanded=[]
    for index,route in enumerate(routes):
        recipients=slip_offices(record) if index==len(routes)-1 else [str(route.get("to","")).split(' — ')[0]]
        for recipient in recipients:
            expanded.append({**route,"to":recipient,"time":"","date":printed_date(route.get("date","")),
                "note":slip_action(record,recipient) if index==len(routes)-1 else route.get("action_taken","")})
    routes=expanded
    return combined_sheet(ROOT/"templates/routing-slip.docx",routes,str(cells.get(mapping.get('subject'),'') or ''),str(cells.get(mapping.get('reference'),'') or ''))

def original_body_tables(children, namespaces):
    return [child for child in children if child.tag == "{"+namespaces["w"]+"}tbl"]

def office_converter():
    for filename in ("soffice.com", "soffice.exe"):
        private = ROOT / "libreoffice/program" / filename
        if private.is_file():
            return str(private)
    executable = shutil.which("soffice") or shutil.which("libreoffice")
    if executable:
        return executable
    if os.name == "nt":
        for env in ("PROGRAMFILES", "PROGRAMFILES(X86)"):
            for filename in ("soffice.com", "soffice.exe"):
                candidate = Path(os.environ.get(env, "")) / "LibreOffice/program" / filename
                if candidate.is_file():
                    return str(candidate)
    return None

def render_slip_pdf(docx_bytes):
    return render_office_pdf(docx_bytes, ".docx")

def render_office_pdf(docx_bytes, extension):
    """Export through the bundled renderer, or the developer's office renderer."""
    key = ("pdf", extension, hashlib.sha256(docx_bytes).digest())
    cached = RENDER_CACHE.get(key)
    if cached is not None:
        return cached
    converter = office_converter()
    with PRINT_LOCK, tempfile.TemporaryDirectory(prefix="ncsc-print-") as folder:
        cached = RENDER_CACHE.get(key)
        if cached is not None:
            return cached
        directory = Path(folder)
        source = directory / ("Routing-Slip"+extension)
        destination = directory / "Routing-Slip.pdf"
        source.write_bytes(docx_bytes)
        if converter:
            profile = (directory / "office-profile").as_uri()
            command = [converter, "-env:UserInstallation="+profile, "--headless", "--convert-to", "pdf",
                       "--outdir", str(directory), str(source)]
        elif os.name == "nt" and extension == ".docx":
            # Word is used only on the local host through its installed COM server.
            script = ROOT / "print-with-word.ps1"
            command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                       "-File", str(script), "-Source", str(source), "-Destination", str(destination)]
        else:
            raise ValueError("Install LibreOffice on the host for PDF print preview, or download the filled Word template and print it in Word.")
        try:
            result = subprocess.run(command, capture_output=True, timeout=90, check=False,
                                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        except subprocess.TimeoutExpired:
            raise ValueError("The office application took too long. Download the Word template to print it.")
        if result.returncode or not destination.is_file():
            raise ValueError("Print preview needs Microsoft Word or LibreOffice on the host. You can download and print the exact filled Word template.")
        return RENDER_CACHE.put(key, destination.read_bytes())

def selected_records(c, user, ids, limit=100):
    if not isinstance(ids, list) or not ids or len(ids) > limit:
        raise ValueError(f"Select between 1 and {limit} documents.")
    if len(ids)>100:prepare_record_batch(c)
    elif len(ids)>1:prepare_record_batch(c,record_ids=ids)
    records = []
    for rid in dict.fromkeys(str(value) for value in ids):
        record = get_record(c, rid)
        if not department_access(user, record):
            raise PermissionError('One of the selected documents is outside your division access.')
        if record["deleted_at"]:
            raise ValueError("Restore deleted documents before printing or exporting them.")
        records.append(record)
    return records

def filled_slips(c, records):
    """Combine filled copies of the original template without rebuilding the form."""
    from lxml import etree
    ns = {"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    documents = []
    for record in records:
        events = c.execute("SELECT * FROM events WHERE record_id=? ORDER BY id", (record["id"],)).fetchall()
        documents.append(filled_docx(record, events))
    if len(documents) == 1:
        return documents[0]
    with ZipFile(io.BytesIO(documents[0])) as source:
        root = etree.fromstring(source.read("word/document.xml"))
        body = root.find("w:body", ns)
        section = body.find("w:sectPr", ns)
        for raw in documents[1:]:
            with ZipFile(io.BytesIO(raw)) as part:
                incoming = etree.fromstring(part.read("word/document.xml")).find("w:body", ns)
                paragraph = etree.Element("{"+ns["w"]+"}p")
                run = etree.SubElement(paragraph, "{"+ns["w"]+"}r")
                etree.SubElement(run, "{"+ns["w"]+"}br").set("{"+ns["w"]+"}type", "page")
                body.insert(body.index(section), paragraph)
                for child in incoming:
                    if child.tag != "{"+ns["w"]+"}sectPr":
                        body.insert(body.index(section), copy.deepcopy(child))
        output = io.BytesIO()
        with ZipFile(output, "w") as destination:
            for info in source.infolist():
                destination.writestr(info, etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
                                    if info.filename == "word/document.xml" else source.read(info.filename))
        return output.getvalue()

def slip_offices(record):
    # A personnel route keeps a row per person, using the office/code rather than a name.
    groups=record.get('assignments',[])
    if groups:return [g['division'] for g in groups for _ in (g['user_ids'] or [None])]
    raw=str(record['cells'].get(record['mappings'].get('assigned'),'') or '')
    return [part.strip() for part in re.split(r'[/;]',raw) if part.strip()] or ['']

def slip_action(record, office=''):
    columns=record['columns'];cells=record['cells']
    specific=next((h for h in columns if norm(h)==('actiontaken'+norm(office))),None)
    common=next((h for h in columns if norm(h)=='actiontaken'),None)
    column=specific or common
    if column is not None:return str(cells.get(column,'') or '')
    return str(cells.get(record['mappings'].get('action'),'') or '')

def print_time_value(value):
    value=str(value or '').strip()
    if not value:return ''  # The renderer fills the printing time, once per generated sheet set.
    match=re.fullmatch(r'(\d{1,2}):(\d{2})\s*(AM|PM)?',value,re.I)
    if not match:raise ValueError('Choose a valid printing time with hour, minute and AM/PM.')
    hour,minute,period=int(match[1]),int(match[2]),(match[3] or '').upper()
    if minute>59 or (period and not 1<=hour<=12) or (not period and not 0<=hour<=23):
        raise ValueError('Choose a valid printing time.')
    if not period:period='PM' if hour>=12 else 'AM';hour=hour%12 or 12
    return f'{hour:02d}:{minute:02d} {period}'

def shared_slip_draft(c, records):
    rows=[];catalog=department_catalog(c)
    for record in records:
        entry=c.execute("SELECT route FROM events WHERE record_id=? AND route IS NOT NULL ORDER BY id DESC LIMIT 1",(record['id'],)).fetchone()
        route=json.loads(entry['route']) if entry else {}
        cells,mapping=record['cells'],record['mappings'];recipients=slip_offices(record)
        source_from=next((str(cells.get(h,'') or '') for h in record['columns'] if norm(h)=='from'),'')
        from_value=source_from or route.get('from','ORD');from_codes=assigned_departments(from_value,catalog)
        if from_codes:from_value=' / '.join(from_codes)
        for index,recipient in enumerate(recipients):
            reference=str(cells.get(mapping.get('reference'),'') or '')
            if len(reference)>60:raise ValueError('A source reference is too long for the slip header. Review the worksheet reference mapping before printing.')
            row={'id':record['id'],'version':record['version'],'reference':reference,
                'subject':str(cells.get(mapping.get('subject'),'') or ''),'from':from_value,
                'to':recipient,'date':str(cells.get(mapping.get('hard')) or route.get('date','')),'calendar_date':normalized_date(cells.get(mapping.get('hard')) or route.get('date','')),'time':'',
                'note':slip_action(record,recipient),'sign':'','received':''}
            if len(recipients)>1:row['row_key']=record['id']+':'+str(index)
            rows.append(row)
    if len(rows)>200:raise ValueError('This selection has more than 200 routing rows. Print fewer documents or recipients at a time.')
    return {'subject':str(records[0]['cells'].get(records[0]['mappings'].get('subject'),'') or '')[:200] if len(records)==1 else 'SELECTED DOCUMENTS',
        'rows':rows,'action_options':[f'{i} - {text}' for i,text in enumerate(ACTIONS,1)]}

def combined_document_rows(c, records, overrides=None):
    from routing import combined_sheet, printed_date
    draft=shared_slip_draft(c,records)
    if overrides is not None:
        if not isinstance(overrides,dict):raise ValueError('Review the print-only slip details.')
        title=overrides.get('subject')
        if not isinstance(title,str) or not title.strip() or len(title)>200:raise ValueError('Enter a slip subject of up to 200 characters.')
        edits=overrides.get('rows')
        if not isinstance(edits,list) or not len(draft['rows'])<=len(edits)<=200:raise ValueError('Review every saved routing row and use up to 200 rows per print job.')
        by_id={row.get('row_key',row.get('id')):row for row in edits if isinstance(row,dict) and isinstance(row.get('id'),str) and isinstance(row.get('row_key',row.get('id')),str)}
        expected={r.get('row_key',r['id']) for r in draft['rows']}
        if len(by_id)!=len(edits) or not expected.issubset(by_id):raise ValueError('The slip selection does not match the requested documents.')
        parents={r['id']:r for r in records}
        for edit in edits:
            key=edit.get('row_key',edit['id'])
            if key in expected:continue
            parent=parents.get(edit['id'])
            if not parent or not re.fullmatch(re.escape(edit['id'])+r':extra-[1-9]\d*',key):raise ValueError('An added routing row must use a selected document reference.')
            draft['rows'].append({'id':parent['id'],'version':parent['version'],'row_key':key,
                'reference':str(parent['cells'].get(parent['mappings'].get('reference'),'') or ''),
                'subject':'','from':'ORD','to':'','date':'','time':'','note':'','sign':'','received':''})
        limits={'subject':500,'from':120,'to':200,'date':80,'time':80,'note':3000,'sign':120,'received':200}
        for row in draft['rows']:
            edit=by_id[row.get('row_key',row['id'])]
            if edit.get('id')!=row['id'] or edit.get('version')!=row['version']:raise ValueError('A saved document changed. Reopen the printing page to refresh the slip.')
            if set(edit)-set(limits)-{'id','version','row_key'}:raise ValueError('Only print-only slip fields can be edited. References stay unchanged.')
            for key,limit in limits.items():
                if key in edit:
                    if not isinstance(edit[key],str) or len(edit[key])>limit:raise ValueError('The slip field '+key+' exceeds its allowed text length.')
                    if key=='date' and edit[key]:
                        try:date.fromisoformat(edit[key])
                        except ValueError:raise ValueError('Choose a valid calendar date for the slip.')
                    row[key]=print_time_value(edit[key]) if key=='time' else edit[key]
        draft['subject']=title.strip()
    rows=[{**row,'date':printed_date(row['date'])} for row in draft['rows']]
    return combined_sheet(ROOT/'templates/routing-slip.docx',rows,draft['subject'])

def batch_document(c, records, mode, overrides=None):
    if mode == "combined":
        return combined_document_rows(c, records, overrides)
    if mode == "individual" and overrides is None:
        return filled_slips(c, records)
    raise ValueError("Choose combined rows or individual routing slips. Individual slips use saved details.")

def export_package(records, format, paper="compact"):
    if paper not in ("compact", "a4"):
        raise ValueError("Choose compact pages or A4 landscape.")
    from reports import make_export
    names = list(dict.fromkeys(r["collection_name"] for r in records))
    title = names[0] if len(names) == 1 else "Selected documents from " + str(len(names)) + " worksheets"
    content, mime = make_export(records, title, format, ROOT, render_slip_pdf, paper)
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "-", title).strip(" .")[:110] or "Tracking-Matrix"
    return content, mime, "NCSC-"+name+"."+format

def authorized_file(c, user, fid):
    file = c.execute("SELECT * FROM files WHERE id=?", (fid,)).fetchone()
    if not file:
        raise ValueError("File not found.")
    if not can_oversee(user):
        if file["collection_id"] or file["kind"] == "Original import":
            raise PermissionError("Original workbooks are available to records staff. Use the files attached to your document.")
        if not file["record_id"] or not department_access(user, get_record(c, file["record_id"])):
            raise PermissionError("Access denied.")
    return file

def preview_file(file):
    raw = (FILES/file["path"]).read_bytes()
    extension = Path(file["name"]).suffix.lower()
    if extension in (".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp"):
        return raw, mimetypes.guess_type(file["name"])[0]
    if extension in (".doc", ".docx", ".xlsx", ".xls", ".odt", ".ods", ".ppt", ".pptx"):
        return render_office_pdf(raw, extension), "application/pdf"
    key = ("preview", extension, file["name"], hashlib.sha256(raw).digest())
    cached = RENDER_CACHE.get(key)
    if cached is not None:
        return cached, "text/html; charset=utf-8"
    title = html.escape(file["name"])
    styles = "body{font:14px Arial,sans-serif;margin:24px;color:#24314d}h1{font-size:18px;color:#152467}table{border-collapse:collapse;width:100%}td,th{border:1px solid #d9dfed;padding:9px;vertical-align:top;white-space:pre-wrap;overflow-wrap:anywhere}th{background:#152467;color:white}pre{white-space:pre-wrap;overflow-wrap:anywhere}"
    if extension in (".eml", ".msg"):
        from intake import read_eml, read_msg
        info,attachments=(read_eml if extension == ".eml" else read_msg)(raw)
        body="<table>"+"".join("<tr><th>"+label+"</th><td>"+html.escape(info.get(key,""))+"</td></tr>" for key,label in
            [("subject","Subject"),("sender","From"),("to","To"),("sent","Sent")])+"</table><pre>"+html.escape(info.get("body",""))+"</pre>"
        if attachments:
            body+="<h2>Attachments</h2><ul>"+"".join("<li>"+html.escape(a["name"])+"</li>" for a in attachments)+"</ul>"
    elif extension in (".txt", ".csv", ".log"):
        body = "<pre>"+html.escape(raw.decode("utf-8-sig", errors="replace"))+"</pre>"
    else:
        raise ValueError("This file type can be downloaded and opened in its desktop application. Inline preview is available for PDF, images, Word, Excel and text files.")
    content = ("<!doctype html><html><head><meta charset='utf-8'><meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; style-src 'unsafe-inline'\"><style>"+styles+"</style></head><body><h1>"+title+"</h1>"+body+"</body></html>").encode()
    return RENDER_CACHE.put(key, content), "text/html; charset=utf-8"

class Handler(BaseHTTPRequestHandler):
    server_version = "NCSC-RO1"
    def log_message(self, fmt, *args):
        print(self.address_string(), fmt % args)

    @contextmanager
    def write_transaction(self):
        # A client may immediately refresh after a successful write. Send its
        # response only after SQLite commits, so it cannot read the old state.
        response = None
        with LOCK:
            self._defer_response = True
            self._transaction_response = None
            try:
                with connect() as c:
                    yield c
                response = self._transaction_response
            finally:
                self._defer_response = False
                self._transaction_response = None
        if response:
            self.respond(*response)

    def respond(self, code, data, content_type="application/json", filename=None, cookie=None, inline=False):
        if getattr(self, "_defer_response", False):
            self._transaction_response = (code, data, content_type, filename, cookie, inline)
            return
        if isinstance(data, (dict, list)):
            data = json.dumps(data, ensure_ascii=False).encode()
        elif isinstance(data, str):
            data = data.encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN" if inline else "DENY")
        self.send_header("Cache-Control", "no-store")
        if filename:
            safe = urllib.parse.quote(filename)
            self.send_header("Content-Disposition", ("inline" if inline else "attachment")+"; filename*=UTF-8''" + safe)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(data)

    def session(self):
        jar = cookies.SimpleCookie()
        jar.load(self.headers.get("Cookie", ""))
        token = jar.get("ncsc_session")
        session = SESSIONS.get(token.value if token else "")
        if not session or session["expires"] < time.time():
            return None
        session["expires"] = time.time() + 8 * 3600
        with connect() as c:
            user = c.execute("SELECT id,username,name,role,department,account_type FROM users WHERE id=? AND active=1 AND archived_at IS NULL AND deleted_at IS NULL", (session["user"],)).fetchone()
        return (dict(user), session) if user else None

    def do_GET(self):
        try:
            self.get()
        except PermissionError as exc:
            self.respond(403, {"error":str(exc)})
        except (ValueError, KeyError) as exc:
            self.respond(400, {"error": str(exc)})
        except Exception:
            import traceback
            traceback.print_exc()
            self.respond(500, {"error": "The request failed. Check the server console."})

    def get(self):
        parsed = urllib.parse.urlparse(self.path)
        path, query = parsed.path, urllib.parse.parse_qs(parsed.query)
        if path in ("/", "/assets/workspace-header.svg", "/assets/experiment.css", "/assets/ncsc-official-logo.webp", "/assets/style.css", "/assets/workspace.css", "/assets/ui.js", "/assets/login.css", "/assets/app.js", "/assets/logo.jpg", "/assets/ncsc-banner.jpg", "/assets/login-photo.jpg", "/assets/login-seniors.png", "/assets/login-background.jpg", "/assets/ncsc-official-logo.jpg", "/assets/login-waves.svg", "/assets/login-geometric.png", "/assets/printing.js", "/assets/matrix-letterhead.png", "/assets/matrix-print.js"):
            file = ROOT / ("index.html" if path == "/" else path.lstrip("/"))
            self.respond(200, file.read_bytes(), mimetypes.guess_type(file.name)[0] or "application/octet-stream")
            return
        auth = self.session()
        if path == "/api/health":
            from version import APP_VERSION, PRODUCT
            with connect() as c:
                configured = bool(c.execute("SELECT 1 FROM users LIMIT 1").fetchone())
            self.respond(200, {"product":PRODUCT, "version":APP_VERSION, "configured":configured})
            return
        if path == "/api/me":
            with connect() as c:
                setup = c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
            self.respond(200, {"user": auth[0] if auth else None, "csrf": auth[1]["csrf"] if auth else None, "setup": setup})
            return
        if not auth:
            self.respond(401, {"error": "Please log in."})
            return
        user, session = auth
        if path == "/printing":
            self.respond(200, (ROOT/"printing.html").read_bytes(), "text/html; charset=utf-8")
            return
        if path.startswith("/api/print-page/"):
            from print_jobs import page
            match=re.fullmatch(r"/api/print-page/([0-9a-f]{48})/(\d+)\.png",path)
            if not match:
                raise ValueError("Print page not found.")
            with connect() as c:
                def authorize(ids):
                    try:
                        if len(ids)>1:prepare_record_batch(c,record_ids=ids)
                        records=[get_record(c,rid) for rid in ids]
                        return all(not r["deleted_at"] and department_access(user,r) for r in records)
                    except ValueError:
                        return False
                content=page(match[1],int(match[2]),user["id"],authorize)
            self.respond(200,content,"image/png")
            return
        if path.startswith("/api/draft-file/"):
            if not role_editor(user):
                raise PermissionError("Records access required.")
            folder,metadata=read_draft(path.split("/")[-1],user)
            index=int(query.get("attachment",["-1"])[0])
            entry={"path":"original","name":metadata["info"]["filename"]} if index == -1 else (
                metadata["attachments"][index] if 0 <= index < len(metadata["attachments"]) else None)
            if not entry:
                raise ValueError("Source attachment not found.")
            self.respond(200,(folder/entry["path"]).read_bytes(),"application/octet-stream",entry["name"])
            return
        with connect() as c:
            if path == "/api/dashboard":
                self.respond(200,dashboard_snapshot(c,user,query.get("day",[""])[0],query.get("year",[""])[0],
                    query.get("metric",[""])[0],int(query.get("page",["1"])[0])))
            elif path == '/api/register-catalog':
                self.respond(200, CATALOG)
            elif path == "/api/collections":
                batch=prepare_record_batch(c);counts={}
                for rid,row in batch['rows'].items():
                    if row['deleted_at'] is None and (can_oversee(user) or department_access(user,get_record(c,rid))):
                        counts[row['collection_id']]=counts.get(row['collection_id'],0)+1
                collections = []
                for row in c.execute("SELECT * FROM collections ORDER BY created ASC"):
                    item = dict(row)
                    item["columns"] = json.loads(item["columns"])
                    item["mappings"] = json.loads(item["mappings"])
                    item['count']=counts.get(item['id'],0)
                    if role_editor(user):
                        item["revision"] = collection_revision(c, item["id"])
                    if can_oversee(user) or item["count"]:
                        collections.append(item)
                self.respond(200, collections)
            elif path == "/api/register":
                deleted = query.get("deleted", ["0"])[0] == "1"
                if deleted and not role_editor(user):
                    self.respond(403, {"error": "ORD access required."})
                    return
                prepare_record_batch(c,deleted=deleted)
                clause = "IS NOT NULL" if deleted else "IS NULL"
                records = [get_record(c, row["id"]) for row in c.execute(
                    "SELECT id FROM records WHERE deleted_at " + clause + " ORDER BY rowid DESC")]
                visible=[receipt_state(c,user,r) for r in sorted(records,key=lambda r:(r['sort_date'],r['created'],r['id'])) if department_access(user,r)]
                if query.get('compact',['0'])[0]=='1':
                    for r in visible:
                        for key in ('columns','mappings','collection_name','comment_text','pending_assignments'):r.pop(key,None)
                self.respond(200,visible)
            elif path == "/api/records":
                cid = query.get("collection", [""])[0]
                prepare_record_batch(c,deleted=False,collection=cid)
                records = [get_record(c, row["id"]) for row in c.execute("SELECT id FROM records WHERE collection_id=? AND deleted_at IS NULL ORDER BY rowid", (cid,))]
                self.respond(200, [receipt_state(c,user,r) for r in sorted(records,key=lambda r:(r['sort_date'],r['created'],r['id'])) if department_access(user, r)])
            elif path.startswith("/api/record/"):
                r = get_record(c, path.split("/")[-1])
                if not department_access(user, r):
                    self.respond(403, {"error": 'This record belongs to another division.'})
                    return
                source=c.execute("SELECT info FROM record_sources WHERE record_id=?",(r["id"],)).fetchone()
                r["source"]=json.loads(source["info"]) if source else None
                r["editable_columns"] = editable_columns(user, r)
                r["files"] = [dict(x) for x in c.execute("SELECT id,name,kind,slot FROM files WHERE record_id=? OR collection_id=?", (r["id"], r["collection_id"]))]
                r["events"] = [dict(x) for x in c.execute("SELECT * FROM events WHERE record_id=? ORDER BY id", (r["id"],))]
                if not can_oversee(user):
                    r["files"] = [f for f in r["files"] if f["kind"] != "Original import"]
                else:
                    r["routing_receipts"] = routing_receipts(c, r)
                self.respond(200, receipt_state(c,user,r))
            elif path.startswith("/api/file-preview/"):
                file = authorized_file(c, user, path.split("/")[-1])
                content, mime = preview_file(file)
                self.respond(200, content, mime, inline=True)
            elif path.startswith("/api/file/"):
                file = authorized_file(c, user, path.split("/")[-1])
                self.respond(200, (FILES/file["path"]).read_bytes(), "application/octet-stream", file["name"])
            elif path.startswith("/api/docx/"):
                r = get_record(c, path.split("/")[-1])
                if not department_access(user, r):
                    self.respond(403, {"error": "Access denied."})
                    return
                events = list(c.execute("SELECT * FROM events WHERE record_id=? ORDER BY id", (r["id"],)))
                self.respond(200, filled_docx(r, events), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "Routing-Slip.docx")
            elif path.startswith("/api/print/"):
                r = get_record(c, path.split("/")[-1])
                if not department_access(user, r):
                    self.respond(403, {"error":"Access denied."})
                    return
                events = list(c.execute("SELECT * FROM events WHERE record_id=? ORDER BY id", (r["id"],)))
                self.respond(200, render_slip_pdf(filled_docx(r, events)), "application/pdf")
            elif path == "/api/print-status":
                self.respond(200, {"available":bool(office_converter()) or os.name == "nt"})
            elif path == "/api/directory":
                self.respond(200, [dict(r) for r in c.execute(
                    "SELECT id,name,username,department FROM users WHERE active=1 AND archived_at IS NULL AND account_type='individual' AND role!='viewer' ORDER BY department,name")])
            elif path == "/api/divisions":
                if user['role'] != 'admin': raise PermissionError('Administrator access required.')
                self.respond(200,[dict(row) for row in c.execute('SELECT code,name,archived_at,version FROM departments WHERE deleted_at IS NULL ORDER BY created,code')])
            elif path == "/api/departments":
                catalog = department_catalog(c)
                self.respond(200, [{"code":code,"name":name} for code,name in catalog.items()
                                  if can_oversee(user) or code == user["department"].upper()])
            elif path == "/api/users":
                if user["role"] != "admin":
                    self.respond(403, {"error": "Administrator access required."})
                    return
                self.respond(200, [dict(r) for r in c.execute("SELECT id,username,name,role,department,active,account_type,archived_at FROM users WHERE deleted_at IS NULL ORDER BY name")])
            elif path == "/api/print-batch":
                records = selected_records(c, user, query.get("ids", [""])[0].split(","))
                content = render_slip_pdf(batch_document(c, records, query.get("mode", ["combined"])[0]))
                self.respond(200, content, "application/pdf", "NCSC-Routing-Slips.pdf", inline=True)
            elif path == "/api/export":
                cid = query.get("collection", [""])[0]
                prepare_record_batch(c,deleted=False,collection=cid)
                ids = [row["id"] for row in c.execute("SELECT id FROM records WHERE collection_id=? AND deleted_at IS NULL ORDER BY rowid", (cid,))]
                records = [get_record(c, rid) for rid in ids]
                records = [r for r in records if department_access(user, r)]
                if not records:
                    raise ValueError("No accessible documents to export.")
                c.commit()  # Release the read snapshot before potentially expensive report conversion.
                content, mime, name = export_package(records, query.get("format", ["xlsx"])[0], query.get("paper", ["compact"])[0])
                self.respond(200, content, mime, name)
            else:
                self.respond(404, {"error": "Not found."})

    def do_POST(self):
        try:
            self.post()
        except PermissionError as exc:
            self.respond(403, {"error":str(exc)})
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            self.respond(400, {"error": str(exc)})
        except sqlite3.IntegrityError:
            self.respond(400, {"error": "That username is already in use."})
        except Exception:
            import traceback
            traceback.print_exc()
            self.respond(500, {"error": "The operation failed. Check the server console."})

    def post(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > 25 * 1024 * 1024:
            self.respond(413, {"error": "Upload up to 25 MB at a time."})
            return
        raw = self.rfile.read(length)
        path = urllib.parse.urlparse(self.path).path
        content_type = self.headers.get("Content-Type", "")
        if content_type.startswith("multipart/form-data"):
            body = multipart_form(content_type,raw)
        elif content_type.startswith("application/x-www-form-urlencoded") and path == "/matrix-print":
            body = {key: values[0] for key, values in urllib.parse.parse_qs(raw.decode("utf-8")).items()}
        else:
            body = json.loads(raw or b"{}")
        if path == "/api/recover":
            with self.write_transaction() as c:
                username = str(body.get("username", "")).strip()
                user = c.execute("SELECT * FROM users WHERE username=? COLLATE NOCASE AND deleted_at IS NULL", (username,)).fetchone()
                code = str(body.get("code", "")).strip().upper()
                if not user or not user["active"] or not user["recovery"] or not password_ok(code, user["recovery"]):
                    self.respond(400, {"error": "The username or recovery code is incorrect."})
                    return
                if len(body.get("password", "")) < 8:
                    raise ValueError("Use at least 8 characters for the new password.")
                new_code = recovery_code()
                c.execute("UPDATE users SET password=?, recovery=? WHERE id=?",
                          (password_hash(body["password"]), password_hash(new_code), user["id"]))
                invalidate_sessions(user["id"])
            self.respond(200, {"ok": True, "recovery_code": new_code})
            return
        if path in ("/api/setup", "/api/login"):
            with self.write_transaction() as c:
                if path == "/api/setup":
                    if not ipaddress.ip_address(self.client_address[0]).is_loopback:
                        raise PermissionError("Create the first administrator on the host PC using http://127.0.0.1:" + str(self.server.server_port) + ". Staff can connect after setup.")
                    if c.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
                        self.respond(403, {"error": "Setup is already complete."})
                        return
                    if len(body.get("password", "")) < 8:
                        raise ValueError("Use at least 8 characters for the password.")
                    username = str(body.get("username", "")).strip()
                    name = str(body.get("name", "")).strip()
                    if not username or not name:
                        raise ValueError("Enter your full name and personal username.")
                    code = recovery_code()
                    codes = {username:code}
                    c.execute("INSERT INTO users(username,password,name,role,department,recovery,account_type) VALUES(?,?,?,?,?,?,?)",
                              (username, password_hash(body["password"]), name, "admin", "ORD", password_hash(code), "individual"))
                username = str(body.get("username", "")).strip()
                attempt_key = (self.client_address[0], username.casefold())
                failures = [at for at in LOGIN_ATTEMPTS.get(attempt_key, []) if time.time() - at < 60]
                if len(failures) >= 8:
                    self.respond(429, {"error": "Too many attempts. Please wait one minute before trying again."})
                    return
                user = c.execute("SELECT * FROM users WHERE username=? COLLATE NOCASE AND deleted_at IS NULL", (username,)).fetchone()
                if not user or not user["active"] or not password_ok(body.get("password", ""), user["password"]):
                    LOGIN_ATTEMPTS[attempt_key] = failures + [time.time()]
                    self.respond(401, {"error": "The username or password is incorrect."})
                    return
                LOGIN_ATTEMPTS.pop(attempt_key, None)
                token = secrets.token_urlsafe(32)
                SESSIONS[token] = {"user": user["id"], "csrf": secrets.token_urlsafe(24), "expires": time.time() + 8 * 3600}
            self.respond(200, {"ok": True, "recovery_codes": codes if path == "/api/setup" else None}, cookie="ncsc_session=" + token + "; HttpOnly; SameSite=Strict; Path=/")
            return
        auth = self.session()
        if not auth:
            self.respond(401, {"error": "Please log in."})
            return
        user, session = auth
        supplied_csrf = body.get("csrf", "") if path == "/matrix-print" else self.headers.get("X-CSRF-Token", "")
        if not isinstance(supplied_csrf, str) or not hmac.compare_digest(supplied_csrf, session["csrf"]):
            self.respond(403, {"error": "Session verification failed. Refresh and retry."})
            return
        if path == "/matrix-print":
            from matrix_print import matrix_html
            with connect() as c:
                records = selected_records(c, user, json.loads(body.get("ids", "[]")), 10000)
                content = matrix_html(records, json.loads(body.get("columns", "null")))
            self.respond(200, content, "text/html; charset=utf-8")
            return
        if path == "/api/logout":
            with LOCK:
                for token, s in list(SESSIONS.items()):
                    if s is session:
                        SESSIONS.pop(token, None)
            self.respond(200, {"ok": True}, cookie="ncsc_session=; Max-Age=0; Path=/")
            return
        if path == "/api/preview":
            if not role_editor(user):
                self.respond(403, {"error": "Records access required."})
                return
            file = body["file"]
            header = body.get("header") or None
            if header and str(header).startswith("{"):
                header = json.loads(header)
            result = parse_file(file["name"], file["data"], header, preserve_layout=body.get("target_kind") in ("internal","external"))
            result = bind_destination(result, body.get('target_kind'), str(body.get('target_key') or ''), str(body.get('target_direction') or ''))
            temp_id = uuid.uuid4().hex
            (FILES / (temp_id + ".pending")).write_bytes(file["data"])
            (FILES / (temp_id + ".json")).write_text(json.dumps({"name": file["name"], "owner": user["id"], "result": result}), encoding="utf-8")
            self.respond(200, {**result, "token": temp_id})
            return
        if path == "/api/document-draft":
            if not role_editor(user):
                raise PermissionError("Records access required.")
            from intake import intake
            file=body.get("file")
            if not isinstance(file,dict) or not file.get("data"):
                raise ValueError("Choose an email or document file.")
            result=intake(file["name"],file["data"],parse_file,canonical_column)
            with LOCK:
                clean_drafts()
                token=uuid.uuid4().hex
                folder=DRAFTS/token
                folder.mkdir()
                (folder/"original").write_bytes(file["data"])
                attachments=[]
                for index,attachment in enumerate(result["attachments"]):
                    path=str(index)+".attachment"
                    (folder/path).write_bytes(attachment["data"])
                    attachments.append({"path":path,"name":attachment["name"],"size":len(attachment["data"])})
                metadata={"owner":user["id"],"info":result["info"],"candidates":result["candidates"],"attachments":attachments}
                (folder/"metadata.json").write_text(json.dumps(metadata),encoding="utf-8")
            self.respond(200,{"token":token,"info":result["info"],"candidates":result["candidates"],"warnings":result["warnings"]})
            return
        if path in ("/api/export", "/api/print-batch", "/api/print-job", "/api/slip-draft"):
            with connect() as c:
                records=selected_records(c,user,body.get('ids'),10000 if path=='/api/export' else 100)
                if path=='/api/slip-draft':
                    self.respond(200,shared_slip_draft(c,records));return
                document=batch_document(c,records,str(body.get('mode','combined')),body.get('draft')) if path in ('/api/print-batch','/api/print-job') else None
            # Conversion runs without holding a database snapshot or a write-blocking read lock.
            if document is not None:
                content=render_slip_pdf(document)
                if path=='/api/print-job':
                    from print_jobs import create
                    self.respond(200,create(content,user['id'],[r['id'] for r in records]))
                else:self.respond(200,content,'application/pdf','NCSC-Routing-Slips.pdf',inline=True)
            else:
                content,mime,name=export_package(records,str(body.get('format','xlsx')),str(body.get('paper','compact')))
                self.respond(200,content,mime,name)
            return
        with self.write_transaction() as c:
            if path == "/api/acknowledge":
                r = get_record(c,body["id"])
                if not may_edit(user) or not (user["id"] in r["assigned_user_ids"] or user["department"].upper() in r["shared_divisions"]):
                    raise PermissionError('This document is not assigned to your account or division inbox.')
                if r["deleted_at"] or body.get("version") != r["version"]:
                    self.respond(409,{"error":"This document changed. Reopen it before acknowledging."})
                    return
                department = user["department"].upper()
                shared = department in r["shared_divisions"]
                timestamp = now()
                personal_added = c.execute("INSERT OR IGNORE INTO acknowledgements VALUES(?,?,?,?)",
                    (r["id"],user["id"],r["routing_revision"],timestamp)).rowcount
                if shared:
                    member_added = c.execute("INSERT OR IGNORE INTO division_member_acknowledgements VALUES(?,?,?,?,?)",
                        (r["id"],department,r["routing_revision"],user["id"],timestamp)).rowcount
                    added = c.execute("INSERT OR IGNORE INTO department_acknowledgements VALUES(?,?,?,?,?)",
                        (r["id"],department,r["routing_revision"],user["id"],timestamp)).rowcount
                else:
                    added = personal_added
                if added:
                    event(c,r["id"],user,"Document acknowledged" + (" for " + department if shared else ""))
                elif shared and member_added and r["is_inter_division"]:
                    event(c,r["id"],user,"Individual acknowledgement recorded (" + department + ")")
                self.respond(200,{"ok":True})
            elif path in ('/api/division-archive','/api/division-restore','/api/division-purge'):
                if user['role'] != 'admin': raise PermissionError('Administrator access required.')
                division=c.execute('SELECT * FROM departments WHERE code=? AND deleted_at IS NULL',(str(body.get('code','')).upper(),)).fetchone()
                if not division: raise ValueError('Division not found.')
                if body.get('version') != division['version']:
                    self.respond(409,{'error':'This division changed. Refresh Account Management before continuing.'}); return
                action=path.rsplit('-',1)[1]
                if action=='purge' and str(body.get('confirmation','')).strip()!=division['code']:
                    raise ValueError('Type the exact division code to confirm permanent deletion.')
                change_division(c,user,division,action)
                self.respond(200,{'ok':True})
            elif path == "/api/departments":
                if user["role"] != "admin":
                    raise PermissionError("Administrator access required.")
                code = str(body.get("code", "")).strip().upper()
                name = str(body.get("name", "")).strip()
                if not re.fullmatch(r"[A-Z][A-Z0-9_-]{1,19}", code) or not 2 <= len(name) <= 120:
                    raise ValueError('Use a 2–20 character division code and a 2–120 character division name.')
                existing=c.execute('SELECT * FROM departments WHERE code=?',(code,)).fetchone()
                if existing and not existing['deleted_at']:
                    raise ValueError('That division code already exists.')
                c.execute('''INSERT INTO departments(code,name,created) VALUES(?,?,?)
                    ON CONFLICT(code) DO UPDATE SET name=excluded.name,created=excluded.created,
                    archived_at=NULL,deleted_at=NULL,version=departments.version+1''',(code,name,now()))
                administration_event(c,user,'Division added',{"code":code,"name":name})
                reconcile_divisions(c,user)
                self.respond(200,{"ok":True,"code":code})
            elif path == "/api/account-purge":
                if user["role"] != "admin":
                    raise PermissionError("Administrator access required.")
                target = c.execute("SELECT * FROM users WHERE id=? AND deleted_at IS NULL",(body["id"],)).fetchone()
                if not target or not target["archived_at"] or target["account_type"] != "individual" or target["id"] == user["id"]:
                    raise ValueError('Only archived individual personnel accounts can be permanently deleted.')
                if body.get("confirmation") != target["username"]:
                    raise ValueError("Type the exact username to confirm permanent account deletion.")
                administration_event(c,user,"Staff login/profile permanently deleted",{"user_id":target["id"],"username":target["username"]})
                # Preserve a non-login identity so private assignments never become shared.
                c.execute("UPDATE users SET username=?,name='Deleted staff account',password=?,recovery=NULL,active=0,deleted_at=? WHERE id=?",
                          ("removed_"+uuid.uuid4().hex,password_hash(secrets.token_urlsafe(48)),now(),target["id"]))
                invalidate_sessions(target["id"])
                self.respond(200,{"ok":True})
            elif path == "/api/import":
                if not role_editor(user):
                    self.respond(403, {"error": "Records access required."})
                    return
                token = body["token"]
                if len(token) != 32 or any(x not in "0123456789abcdef" for x in token):
                    raise ValueError("Invalid import.")
                previous = c.execute("SELECT collections FROM imports WHERE token=?", (token,)).fetchone()
                if previous and not json.loads(previous["collections"]):
                    raise ValueError("The documents from this import were permanently deleted. Upload the file again to create a new import.")
                metadata = json.loads((FILES / (token + ".json")).read_text(encoding="utf-8"))
                if metadata["owner"] != user["id"]:
                    raise ValueError("Import belongs to another user.")
                previous = c.execute("SELECT collections FROM imports WHERE token=?", (token,)).fetchone()
                if previous:
                    self.respond(200, {"collections": json.loads(previous["collections"])})
                    return
                imported = []
                for selected in body["datasets"]:
                    dataset = metadata["result"]["datasets"][selected["index"]]
                    original_columns = dataset["columns"]
                    preserved = bool(dataset.get('preserve_source'))
                    if preserved:
                        columns = original_columns
                        normalized = [dict(zip(columns,row)) for row in dataset['rows']]
                        mappings = dataset.get('mappings') or source_mapping(columns)
                    else:
                        columns, normalized = normalize_table(original_columns, dataset["rows"], selected["mappings"])
                        mappings = automatic_mapping(columns)
                    if any(v not in original_columns for v in selected["mappings"].values() if v):
                        raise ValueError("Column mapping is invalid.")
                    mappings = {k: v for k, v in mappings.items() if v}
                    cid = uuid.uuid4().hex
                    c.execute("INSERT INTO collections(id,name,columns,mappings,created) VALUES(?,?,?,?,?)", (cid, metadata["name"] + " · " + dataset["name"], json.dumps(columns), json.dumps(mappings), now()))
                    if preserved:
                        c.execute('UPDATE collections SET register_key=? WHERE id=?',(dataset['register_key'],cid))
                    for cells in normalized:
                        rid = uuid.uuid4().hex
                        if not preserved and not cells["Ref. No."]:
                            cells["Ref. No."] = next_reference(c)
                        c.execute("INSERT INTO records(id,collection_id,cells,version,created,internal_direction) VALUES(?,?,?,?,?,?)", (rid, cid, json.dumps(cells), 1, now(),dataset.get('internal_direction','')))
                        observe_reference(c,cells.get(mappings.get('reference'),''))
                        event(c, rid, user, "Imported from " + metadata["name"])
                    fid = uuid.uuid4().hex
                    c.execute("INSERT INTO files(id,record_id,collection_id,name,path,kind) VALUES(?,?,?,?,?,?)", (fid, None, cid, metadata["name"], token + ".pending", "Original import"))
                    imported.append(cid)
                if not imported:
                    raise ValueError("Select at least one worksheet or table.")
                c.execute("INSERT INTO imports VALUES(?,?)", (token, json.dumps(imported)))
                self.respond(200, {"collections": imported})
            elif path == '/api/classify-records':
                if not role_editor(user):raise PermissionError('Records administration access required.')
                item=definition(body.get('register_key'))
                if not item:raise ValueError('Choose a destination worksheet.')
                direction=direction_for(item['key'],body.get('internal_direction'))
                try:
                    records=batch_records(c,user,body.get('items'),deleted=False)
                except StaleSelectionError as error:
                    self.respond(409,{'error':str(error)})
                    return
                for record in records:
                    c.execute('UPDATE records SET register_override=?,internal_direction=?,version=version+1 WHERE id=?',
                        (item['key'],direction,record['id']))
                    event(c,record['id'],user,'Register classification: '+item['kind'].title()+' / '+item['name']+(' / '+direction.title() if direction else ''))
                self.respond(200,{'ok':True,'count':len(records)})
            elif path == "/api/save":
                if not may_edit(user):
                    self.respond(403, {"error": "Editing access required."})
                    return
                r = get_record(c, body["id"])
                if not department_access(user, r):
                    self.respond(403, {"error": 'This record belongs to another division.'})
                    return
                if r["deleted_at"]:
                    raise ValueError("Restore this document before editing.")
                if body["version"] != r["version"]:
                    self.respond(409, {"error": "Another user updated this row. Reopen it before saving."})
                    return
                cells = {h: str(body["cells"].get(h, ""))[:20000] for h in r["columns"]}
                if user["role"] == "staff":
                    allowed = editable_columns(user, r)
                    cells = {h: cells[h] if h in allowed else r["cells"].get(h, "") for h in r["columns"]}
                if not r['preserve_source']:
                    cells["Ref. No."] = r["cells"].get("Ref. No.") or next_reference(c)
                observe_reference(c,cells.get(r['mappings'].get('reference'),''))
                old_assigned = r["cells"].get(r["mappings"].get("assigned"), "")
                new_assigned = cells.get(r["mappings"].get("assigned"), "")
                status_column = r["mappings"].get("status")
                if status_column and not r["preserve_source"]:
                    cells[status_column] = canonical_status(cells.get(status_column, ""))
                comment = body.get("comment_text", r["comment_text"])
                if not isinstance(comment,str) or len(comment)>20000:
                    raise ValueError("Enter comments of up to 20,000 characters.")
                if comment != r["comment_text"] and not (r["comment_text"] or
                    canonical_status(r["cells"].get(status_column,"")) == "For Comment" or canonical_status(cells.get(status_column,"")) == "For Comment"):
                    raise ValueError("Set the document to For Comment before entering comments.")
                groups = r["assignments"]
                if role_editor(user):
                    if "assignments" in body or "assigned_user_id" in body or new_assigned != old_assigned:
                        previous = r if new_assigned == old_assigned else None
                        groups = validated_assignments(c,body,new_assigned,r if "assignments" in body else previous)
                    if "assignments" in body:
                        new_assigned = " / ".join(g["division"] for g in groups)
                        if not r["mappings"].get("assigned") and groups:
                            raise ValueError("Map Assigned to in Worksheet settings before assigning recipients.")
                        if r["mappings"].get("assigned"): cells[r["mappings"]["assigned"]] = new_assigned
                staff_id = legacy_assignee(groups)
                rerouted = (new_assigned != old_assigned or groups != r["assignments"] or
                            cells.get(r["mappings"].get("action"), "") != r["cells"].get(r["mappings"].get("action"), ""))
                c.execute("UPDATE records SET cells=?,comment_text=?,assigned_user_id=?,assignments=?,version=version+1,routing_revision=routing_revision+? WHERE id=?",
                          (json.dumps(cells), comment, staff_id, json.dumps(groups), int(rerouted), r["id"]))
                if body.get('resolve_pending'):
                    if not role_editor(user) or 'assignments' not in body or not groups:
                        raise ValueError('Choose recipients before resolving pending assignments.')
                    c.execute("UPDATE records SET pending_assignments='[]' WHERE id=?",(r['id'],))
                event(c, r["id"], user, "Updated record")
                if status_column and canonical_status(cells.get(status_column,""))=="Completed" and canonical_status(r["cells"].get(status_column,""))!="Completed":
                    event(c,r["id"],user,"Document completed")
                if comment != r["comment_text"]:
                    event(c,r["id"],user,"Comments updated: " + (comment or "[cleared]"))
                if groups != r["assignments"]:
                    event(c,r["id"],user,"Assigned staff / divisions: " + "; ".join(recipient_destinations(get_record(c,r["id"]))))
                if new_assigned and rerouted:
                    event(c, r["id"], user, "Routed record", {"from": user["department"], "to": new_assigned,
                          "recipients":recipient_destinations(get_record(c,r["id"])), "date": datetime.now().strftime("%m/%d/%Y"), "time": datetime.now().strftime("%I:%M %p"),
                          "action_taken":cells.get("Action Taken", ""), "received": ""})
                self.respond(200, {"ok": True})
            elif path == "/api/new":
                if not role_editor(user):
                    self.respond(403, {"error": "ORD access required."})
                    return
                if body.get('register_key'):
                    token=body.get('source_token')
                    if token:
                        if c.execute('SELECT 1 FROM purged_drafts WHERE token=?',(token,)).fetchone():raise ValueError('Import this source again before registering.')
                        read_draft(token,user)
                        previous=c.execute('SELECT record_id FROM document_drafts WHERE token=? AND owner=?',(token,user['id'])).fetchone()
                        if previous:
                            record=get_record(c,previous['record_id'])
                            self.respond(200,{'id':record['id'],'collection':record['collection_id']});return
                    item=definition(body['register_key'])
                    if not item:raise ValueError('Choose a valid worksheet.')
                    direction=direction_for(item['key'],body.get('internal_direction'))
                    columns=item['columns'];mapping=source_mapping(columns)
                    cells={h:str(body.get('cells',{}).get(h,''))[:20000] for h in columns}
                    subject=mapping['subject']
                    if item['travel'] and not cells[subject].strip():
                        month=str(body.get('travel_month',''))
                        if not re.fullmatch(r'20\d{2}-(0[1-9]|1[0-2])',month):raise ValueError('Choose a Travel Order month.')
                        # The write transaction serializes concurrent monthly number allocation.
                        numbers=[]
                        for entry in c.execute("SELECT r.cells,c.mappings FROM records r JOIN collections c ON c.id=r.collection_id WHERE COALESCE(NULLIF(r.register_override,''),c.register_key)=?",(item['key'],)):
                            source_subject=json.loads(entry['mappings']).get('subject',subject)
                            match=re.search(r'(?<!\d)'+re.escape(month)+r'-(\d+)(?!\d)',json.loads(entry['cells']).get(source_subject,''))
                            if match:numbers.append(int(match[1]))
                        cells[subject]='TRAVEL ORDER NO. '+month+'-'+str(max(numbers,default=0)+1).zfill(2)
                    if not cells[subject].strip():raise ValueError('Enter a document subject.')
                    if mapping.get('reference'):
                        if not cells[mapping['reference']].strip():cells[mapping['reference']]=next_reference(c,item.get('reference_prefix'))
                        else:observe_reference(c,cells[mapping['reference']])
                    cid=body.get('collection')
                    existing=c.execute('SELECT * FROM collections WHERE id=?',(cid,)).fetchone()
                    if existing and existing['register_key']!=item['key']:raise ValueError('Worksheet does not match the selected register.')
                    if existing and json.loads(existing['columns'])!=columns:
                        existing=None
                    if not existing:
                        existing=next((row for row in c.execute('SELECT * FROM collections WHERE register_key=? ORDER BY created',(item['key'],))
                            if json.loads(row['columns'])==columns),None)
                    if existing:cid=existing['id']
                    else:
                        cid=uuid.uuid4().hex
                        c.execute('INSERT INTO collections(id,name,columns,mappings,created,register_key) VALUES(?,?,?,?,?,?)',
                            (cid,item['name'],json.dumps(columns),json.dumps(mapping),now(),item['key']))
                    rid=uuid.uuid4().hex
                    c.execute('INSERT INTO records(id,collection_id,cells,version,created,internal_direction) VALUES(?,?,?,?,?,?)',(rid,cid,json.dumps(cells),1,now(),direction))
                    assigned=cells.get(mapping.get('assigned'),'')
                    groups=validated_assignments(c,body,assigned)
                    if 'assignments' in body:
                        if groups and not mapping.get('assigned'):raise ValueError('This worksheet has no recipient field.')
                        if mapping.get('assigned'):cells[mapping['assigned']]=' / '.join(g['division'] for g in groups)
                    comment=body.get('comment_text','')
                    if not isinstance(comment,str) or len(comment)>20000 or (comment and canonical_status(cells.get(mapping.get('status'),''))!='For Comment'):
                        raise ValueError('Comments require For Comment status and up to 20,000 characters.')
                    c.execute('UPDATE records SET cells=?,assignments=?,assigned_user_id=?,comment_text=? WHERE id=?',
                        (json.dumps(cells),json.dumps(groups),legacy_assignee(groups),comment,rid))
                    attach_draft_source(c,user,rid,body)
                    event(c,rid,user,'Document Registered')
                    if groups:
                        event(c,rid,user,"Routed record")
                    self.respond(200,{'id':rid,'collection':cid})
                    return
                source_token=body.get("source_token")
                source=None
                if source_token:
                    if c.execute("SELECT 1 FROM purged_drafts WHERE token=?", (source_token,)).fetchone():
                        raise ValueError("This source was already registered and permanently deleted. Import it again to create a new document.")
                    folder,metadata=read_draft(source_token,user)
                    previous=c.execute("SELECT record_id FROM document_drafts WHERE token=? AND owner=?",(source_token,user["id"])).fetchone()
                    if previous:
                        record=get_record(c,previous["record_id"])
                        self.respond(200,{"id":record["id"],"collection":record["collection_id"]})
                        return
                    candidate_index=int(body.get("source_row",0))
                    if candidate_index<0 or candidate_index>=len(metadata["candidates"]):
                        raise ValueError("Choose a source row from the file preview.")
                    candidate=metadata["candidates"][candidate_index]
                    source={**metadata["info"],"source_reference":candidate.get("source_reference",""),
                            "sheet":candidate.get("sheet",""),"row":candidate.get("row",""),
                            "attachment_count":len(metadata["attachments"])}
                cid = body.get("collection")
                collection = c.execute("SELECT * FROM collections WHERE id=?", (cid,)).fetchone()
                if collection and collection['register_key']:
                    raise ValueError('Choose this document through its original worksheet register.')
                extra=[]
                if source_token:
                    extra=[h for h in candidate["cells"] if h not in STANDARD]
                if not collection:
                    subject = str(body.get("cells", {}).get("Subject", "")).strip()
                    if not subject:
                        raise ValueError("Enter a document subject.")
                    cid = uuid.uuid4().hex
                    columns=list(dict.fromkeys(STANDARD+extra))
                    c.execute("INSERT INTO collections(id,name,columns,mappings,created) VALUES(?,?,?,?,?)",
                              (cid, (source["filename"] if source else subject)[:200], json.dumps(columns), json.dumps(automatic_mapping(columns)), now()))
                    collection = c.execute("SELECT * FROM collections WHERE id=?", (cid,)).fetchone()
                columns = json.loads(collection["columns"])
                mapping = json.loads(collection["mappings"])
                additions=[h for h in extra if h not in columns]
                if additions:
                    columns+=additions
                    c.execute("UPDATE collections SET columns=? WHERE id=?",(json.dumps(columns),cid))
                    c.execute("UPDATE records SET version=version+1 WHERE collection_id=?",(cid,))
                cells = {h: str(body.get("cells", {}).get(h, ""))[:20000] for h in columns}
                subject = cells.get(mapping.get("subject"), "").strip()
                if not subject:
                    raise ValueError("Enter a document subject. Map the Subject column in worksheet settings if needed.")
                for followup in ("Action Taken", "MOV 1", "MOV 2"):
                    cells[followup] = ""
                # Source serial/reference numbers never become the new register identity.
                for column in columns:
                    if norm(column) in ("no","rowno","rownumber","sourcerowno","sourcerownumber","serialno","serialnumber","sno"):
                        cells[column]=""
                reference = mapping.get("reference")
                if reference:
                    cells[reference] = next_reference(c)
                observe_reference(c,cells.get(mapping.get('reference'),''))
                assigned = cells.get(mapping.get("assigned"), "")
                status_column = mapping.get("status")
                if status_column:
                    cells[status_column] = canonical_status(cells.get(status_column, ""))
                groups = validated_assignments(c,body,assigned)
                staff_id = legacy_assignee(groups)
                if "assignments" in body:
                    assigned = " / ".join(g["division"] for g in groups)
                    if not mapping.get("assigned") and groups:
                        raise ValueError("Map Assigned to in Worksheet settings before assigning recipients.")
                    if mapping.get("assigned"): cells[mapping["assigned"]] = assigned
                rid = uuid.uuid4().hex
                comment = body.get("comment_text", "")
                if not isinstance(comment,str) or len(comment)>20000 or (comment and cells.get(status_column)!="For Comment"):
                    raise ValueError("Comments require For Comment status and must be up to 20,000 characters.")
                c.execute("INSERT INTO records(id,collection_id,cells,version,created,assigned_user_id,comment_text,assignments) VALUES(?,?,?,?,?,?,?,?)",
                          (rid, cid, json.dumps(cells), 1, now(), staff_id, comment, json.dumps(groups)))
                event(c, rid, user, 'Document Registered')
                if comment:
                    event(c,rid,user,"Comments added: " + comment)
                if staff_id:
                    staff_name = c.execute("SELECT name FROM users WHERE id=?", (staff_id,)).fetchone()["name"]
                    event(c, rid, user, "Assigned staff: " + staff_name)
                elif groups:
                    event(c,rid,user,"Assigned personnel / divisions: " + "; ".join(recipient_destinations(get_record(c,rid))))
                if source:
                    entries=[{"path":"original","name":source["filename"],"kind":
                              "Original import" if source["type"]=="Spreadsheet" else "Source email" if source["type"]=="Email" else "Source document"}]+metadata["attachments"]
                    for entry in entries:
                        fid=uuid.uuid4().hex
                        shutil.copyfile(folder/entry["path"],FILES/fid)
                        c.execute("INSERT INTO files(id,record_id,collection_id,name,path,kind,slot) VALUES(?,?,?,?,?,?,?)",
                                  (fid,rid,None,entry["name"],fid,entry.get("kind","Email attachment"),1))
                    c.execute("INSERT INTO record_sources VALUES(?,?)",(rid,json.dumps(source)))
                    c.execute("INSERT INTO document_drafts VALUES(?,?,?)",(source_token,user["id"],rid))
                    event(c,rid,user,"Registered from "+source["filename"]+" ("+str(len(metadata["attachments"]))+" attachments)")
                if assigned:
                    event(c, rid, user, "Routed record", {"from":user["department"], "to":assigned,
                          "recipients":recipient_destinations(get_record(c,rid)), "date":datetime.now().strftime("%m/%d/%Y"), "time":datetime.now().strftime("%I:%M %p"),
                          "action_taken":cells.get("Action Taken", ""), "received":""})
                self.respond(200, {"id": rid, "collection": cid})
            elif path == "/api/archive-collections":
                if not role_editor(user):
                    raise PermissionError("Records administration access required.")
                items = body.get("items")
                if not isinstance(items, list) or not 1 <= len(items) <= 10000:
                    raise ValueError("Select at least one imported file or worksheet.")
                records, seen = [], set()
                for item in items:
                    if not isinstance(item, dict) or not isinstance(item.get("id"), str) or item["id"] in seen:
                        raise ValueError("Invalid or duplicate worksheet selection.")
                    cid = item["id"]
                    if not c.execute("SELECT 1 FROM collections WHERE id=?", (cid,)).fetchone() or item.get("revision") != collection_revision(c, cid):
                        self.respond(409, {"error":"A selected worksheet changed. Refresh and select again. No documents were moved."})
                        return
                    records += [get_record(c, row["id"]) for row in c.execute("SELECT id FROM records WHERE collection_id=? AND deleted_at IS NULL", (cid,))]
                    seen.add(cid)
                if not records or len(records) > 10000:
                    raise ValueError("Select worksheets containing between 1 and 10,000 active documents.")
                for record in records:
                    c.execute("UPDATE records SET deleted_at=?,version=version+1 WHERE id=?", (now(), record["id"]))
                    event(c, record["id"], user, 'Moved to Deleted Documents (selected imported worksheets)')
                self.respond(200, {"ok":True,"count":len(records)})
            elif path in ("/api/restore-batch", "/api/purge-batch"):
                if not role_editor(user):
                    raise PermissionError("Records administration access required.")
                if path == "/api/purge-batch" and user["role"] != "admin":
                    raise PermissionError("Only an administrator can permanently delete documents.")
                records = batch_records(c, user, body.get("items"), deleted=True)
                if path == "/api/purge-batch":
                    if str(body.get("confirmation", "")).strip() != "DELETE " + str(len(records)):
                        raise ValueError("Type DELETE followed by the selected document count to confirm.")
                    for record in records:
                        permanently_delete(c, record, user, commit=False)
                    c.commit()
                    pending = finish_file_deletions(c)
                    self.respond(200, {"ok":True,"count":len(records),"cleanup_pending":pending})
                else:
                    for record in records:
                        c.execute("UPDATE records SET deleted_at=NULL,version=version+1 WHERE id=?", (record["id"],))
                        event(c, record["id"], user, "Document restored (selected batch)")
                    self.respond(200, {"ok":True,"count":len(records)})
            elif path == "/api/archive-batch":
                if not role_editor(user):
                    raise PermissionError("Records administration access required.")
                items = body.get("items")
                if not isinstance(items, list) or not 1 <= len(items) <= 10000:
                    raise ValueError("Select between 1 and 10,000 documents.")
                records, seen = [], set()
                # Validate the entire batch before changing any row.
                for item in items:
                    if not isinstance(item, dict) or not isinstance(item.get("id"), str) or item["id"] in seen:
                        raise ValueError("The selection contains invalid or duplicate documents.")
                    r = get_record(c, item["id"])
                    if r["deleted_at"] or item.get("version") != r["version"]:
                        self.respond(409, {"error":"A selected document changed or was deleted. Refresh and select the documents again. No documents were moved."})
                        return
                    if not department_access(user, r):
                        raise PermissionError("One of the selected documents is outside your access.")
                    records.append(r)
                    seen.add(r["id"])
                at = now()
                for r in records:
                    c.execute("UPDATE records SET deleted_at=?,version=version+1 WHERE id=?", (at, r["id"]))
                    event(c, r["id"], user, 'Moved to Deleted Documents (selected batch)')
                self.respond(200, {"ok":True, "count":len(records)})
            elif path == "/api/purge":
                if user["role"] != "admin":
                    raise PermissionError("Only an administrator can permanently delete documents.")
                r = get_record(c, body["id"])
                if not r["deleted_at"]:
                    raise ValueError('Move the document to Deleted Documents first.')
                if body.get("version") != r["version"]:
                    self.respond(409, {"error":'This document changed. Refresh Deleted Documents before continuing.'})
                    return
                reference = r["cells"].get("Ref. No.", "") or r["id"][:8].upper()
                if str(body.get("confirmation", "")).strip() != reference:
                    raise ValueError("Type the exact reference number to confirm permanent deletion.")
                pending = permanently_delete(c, r, user)
                self.respond(200, {"ok":True, "cleanup_pending":pending})
            elif path in ("/api/archive", "/api/restore"):
                if not role_editor(user):
                    self.respond(403, {"error": "ORD access required."})
                    return
                r = get_record(c, body["id"])
                if body.get("version") != r["version"]:
                    self.respond(409, {"error": "This record changed. Refresh before continuing."})
                    return
                deleted = now() if path == "/api/archive" else None
                c.execute("UPDATE records SET deleted_at=?,version=version+1 WHERE id=?", (deleted, r["id"]))
                event(c, r["id"], user, 'Moved to Deleted Documents' if deleted else "Document restored")
                self.respond(200, {"ok": True})
            elif path in ("/api/account-archive", "/api/account-restore"):
                if user["role"] != "admin":
                    raise PermissionError("Administrator access required.")
                target = c.execute("SELECT * FROM users WHERE id=? AND deleted_at IS NULL", (body["id"],)).fetchone()
                if not target:
                    raise ValueError("Staff account not found.")
                if target["id"] == user["id"]:
                    raise ValueError("You cannot archive your signed-in account.")
                archive = path == "/api/account-archive"
                if not archive: require_department(c,target['department'])
                c.execute('DELETE FROM division_account_holds WHERE user_id=?',(target['id'],))
                if archive and target["archived_at"]:
                    raise ValueError("This account is already archived.")
                if not archive and not target["archived_at"]:
                    raise ValueError("This account is not archived.")
                if archive and target["role"] == "admin" and target["active"] and c.execute(
                        "SELECT COUNT(*) FROM users WHERE role='admin' AND active=1 AND archived_at IS NULL").fetchone()[0] <= 1:
                    raise ValueError("Keep at least one active administrator account.")
                c.execute("UPDATE users SET active=0,archived_at=?,recovery=NULL WHERE id=?",
                          (now() if archive else None, target["id"]))
                invalidate_sessions(target["id"])
                administration_event(c, user, "Account archived" if archive else "Account restored",
                                     {"user_id":target["id"], "username":target["username"]})
                self.respond(200, {"ok":True})
            elif path == "/api/account-update":
                if user["role"] != "admin":
                    self.respond(403, {"error": "ORD administrator access required."})
                    return
                target = c.execute("SELECT * FROM users WHERE id=? AND deleted_at IS NULL", (body["id"],)).fetchone()
                if not target:
                    raise ValueError('Division account not found.')
                if target["archived_at"]:
                    raise ValueError("Restore this archived account before editing or enabling it.")
                username = str(body.get("username", "")).strip().upper()
                name = str(body.get("name", "")).strip()
                department = require_department(c, body.get("department", ""))
                role = str(body.get("role", "staff"))
                account_type = str(body.get("account_type", "individual"))
                active = 1 if body.get("active", True) else 0
                if account_type not in ("individual", "department"):
                    raise ValueError("Invalid account type.")
                if not username or not name or not department:
                    raise ValueError('Complete the division details.')
                if role not in ("admin", "records", "staff", "viewer"):
                    raise ValueError("Invalid access setting.")
                if target["id"] == user["id"] and not active:
                    raise ValueError("You cannot disable your current account.")
                if target["role"] == "admin" and target["active"] and (role != "admin" or not active) and c.execute(
                    "SELECT COUNT(*) FROM users WHERE role='admin' AND active=1").fetchone()[0] == 1:
                    raise ValueError("Keep at least one ORD administrator account.")
                duplicate = c.execute("SELECT id FROM users WHERE username=? COLLATE NOCASE AND id<>?",
                                      (username, target["id"])).fetchone()
                if duplicate:
                    raise ValueError('That division username already exists.')
                c.execute("UPDATE users SET username=?,name=?,department=?,role=?,active=?,account_type=? WHERE id=?",
                          (username, name, department, role, active, account_type, target["id"]))
                c.execute('DELETE FROM division_account_holds WHERE user_id=?',(target['id'],))
                reconcile_divisions(c,user)
                if not active:
                    invalidate_sessions(target["id"])
                self.respond(200, {"ok": True})
            elif path == "/api/account-recovery":
                if user["role"] != "admin":
                    self.respond(403, {"error": "ORD administrator access required."})
                    return
                target = c.execute("SELECT id,archived_at FROM users WHERE id=? AND deleted_at IS NULL", (body["id"],)).fetchone()
                if not target:
                    raise ValueError('Division account not found.')
                if target["archived_at"]:
                    raise ValueError("Restore this archived account before generating a recovery code.")
                code = recovery_code()
                c.execute("UPDATE users SET recovery=? WHERE id=?", (password_hash(code), target["id"]))
                self.respond(200, {"recovery_code": code})
            elif path == "/api/attach":
                if not may_edit(user):
                    self.respond(403, {"error": "Editing access required."})
                    return
                r = get_record(c, body["record"])
                if not department_access(user, r):
                    self.respond(403, {"error": "Access denied."})
                    return
                if r["deleted_at"]:
                    raise ValueError("Restore the document before uploading files.")
                if body.get("version") and int(body["version"]) != r["version"]:
                    self.respond(409, {"error":"This record changed. Reopen it before uploading."})
                    return
                file, fid = body["file"], uuid.uuid4().hex
                kind = "MOV" if str(body.get("kind","MOV")).upper().startswith("MOV") else "Document"
                slot = int(body.get("slot", 1))
                if slot not in (1,2):
                    raise ValueError("Choose MOV 1 or MOV 2.")
                (FILES / fid).write_bytes(file["data"])
                c.execute("INSERT INTO files(id,record_id,collection_id,name,path,kind,slot) VALUES(?,?,?,?,?,?,?)",
                          (fid,r["id"],None,file["name"],fid,kind,slot))
                c.execute("UPDATE records SET version=version+1 WHERE id=?", (r["id"],))
                event(c,r["id"],user, "Added " + ("MOV "+str(slot) if kind=="MOV" else "document") + " — " + file["name"])
                self.respond(200, {"ok": True})
            elif path == "/api/columns":
                if not role_editor(user):
                    self.respond(403, {"error": "Records access required."})
                    return
                col = c.execute("SELECT * FROM collections WHERE id=?", (body["id"],)).fetchone()
                if not col:
                    raise ValueError("Collection not found.")
                if col['register_key']:
                    raise ValueError('Original workbook columns are retained in this Experiment version.')
                original = json.loads(col["columns"])
                additions = [str(name).strip()[:150] for name in body.get("add",[]) if str(name).strip()]
                columns = list(dict.fromkeys(original + additions))
                mappings = body["mappings"]
                if any(value not in columns for value in mappings.values() if value):
                    raise ValueError("Choose a valid column.")
                records = c.execute("SELECT id,cells FROM records WHERE collection_id=?", (col["id"],)).fetchall()
                raw_cells = [json.loads(row["cells"]) for row in records]
                headers, normalized = normalize_table(columns, [[cells.get(h,"") for h in columns] for cells in raw_cells], mappings)
                normalized_mapping = automatic_mapping(headers)
                for row,cells in zip(records,normalized):
                    observe_reference(c,cells.get(normalized_mapping.get('reference'),''))
                    c.execute("UPDATE records SET cells=?,version=version+1 WHERE id=?", (json.dumps(cells),row["id"]))
                c.execute("UPDATE collections SET columns=?,mappings=? WHERE id=?",
                          (json.dumps(headers),json.dumps(normalized_mapping),col["id"]))
                self.respond(200, {"ok": True})
            elif path == "/api/users":
                if user["role"] != "admin":
                    self.respond(403, {"error": "Administrator access required."})
                    return
                if len(body.get("password", "")) < 8:
                    raise ValueError("Use a password of at least 8 characters.")
                if body["role"] not in ("admin", "records", "staff", "viewer"):
                    raise ValueError("Invalid role.")
                if not all(body.get(k, "").strip() for k in ("username", "name", "department")):
                    raise ValueError("Complete all account details.")
                if c.execute("SELECT id FROM users WHERE username=? COLLATE NOCASE", (body["username"].strip(),)).fetchone():
                    raise ValueError('That division username already exists.')
                code = recovery_code()
                c.execute("INSERT INTO users(username,password,name,role,department,recovery) VALUES(?,?,?,?,?,?)",
                          (body["username"].strip(), password_hash(body["password"]), body["name"].strip(),
                           body["role"], require_department(c,body["department"]), password_hash(code)))
                self.respond(200, {"ok": True, "recovery_code": code})
            elif path == "/api/password":
                credentials = c.execute("SELECT password,recovery FROM users WHERE id=?", (user["id"],)).fetchone()
                if not password_ok(body.get("current", ""), credentials["password"]):
                    raise ValueError("Current password is incorrect.")
                code = str(body.get("code", "")).strip().upper()
                if not code or not credentials["recovery"] or not password_ok(code, credentials["recovery"]):
                    raise ValueError("Enter your valid generated recovery code. If you lost it, request a replacement from the administrator.")
                if len(body.get("password", "")) < 8:
                    raise ValueError("Use at least 8 characters.")
                if body.get("confirmation") != body["password"]:
                    raise ValueError("The new password and confirmation do not match.")
                new_code = recovery_code()
                c.execute("UPDATE users SET password=?,recovery=? WHERE id=?",
                          (password_hash(body["password"]), password_hash(new_code), user["id"]))
                administration_event(c, user, "Password changed with recovery-code verification", {"account_id":user["id"]})
                # Keep this verified session; other sessions must use the new password.
                for token, other in list(SESSIONS.items()):
                    if other["user"] == user["id"] and other is not session:
                        SESSIONS.pop(token, None)
                self.respond(200, {"ok": True,"recovery_code":new_code})
            else:
                self.respond(404, {"error": "Not found."})

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    init()
    print(f"NCSC RO1 ready at http://{args.host}:{args.port}")
    print("Create the first administrator on the host computer before enabling LAN access.")
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    if args.open_browser:
        import webbrowser
        threading.Timer(0.5, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")).start()
    server.serve_forever()
