#!/usr/bin/env python3
"""Build a reusable SQLite search index from an existing APK audit, without APK access."""
import argparse
import collections
import json
import sqlite3
from pathlib import Path

EXPECTED_SHA="d2cb0b20da2391e702bed71dea57fbeb1f69f809531f44bea69f9924348b0e88"

TABLES={
    "archive":("entry_id INTEGER PRIMARY KEY,path TEXT,kind TEXT,status TEXT,sha256 TEXT,bytes INTEGER",("entry_id","path","kind","status","sha256","bytes")),
    "unity_files":("file_id TEXT PRIMARY KEY,entry_id INTEGER,name TEXT,inner_path TEXT,type TEXT,unity_version TEXT,objects INTEGER,externals INTEGER",("file_id","entry_id","name","inner_path","type","unity_version","objects","externals")),
    "objects":("file_id TEXT,path_id INTEGER,entry_id INTEGER,type TEXT,name TEXT,byte_size INTEGER,PRIMARY KEY(file_id,path_id)",("file_id","path_id","entry_id","type","name","byte_size")),
    "aliases":("entry_id INTEGER,alias TEXT,path_id INTEGER,file_id TEXT,file_index INTEGER,type TEXT",("entry_id","alias","path_id","file_id","file_index","type")),
    "dependencies":("entry_id INTEGER,file_id TEXT,external_index INTEGER,path TEXT,name TEXT,guid TEXT,type TEXT",("entry_id","file_id","external_index","path","name","guid","type")),
    "errors":("stage TEXT,entry TEXT,error TEXT",("stage","entry","error")),
}
def rows(path):
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)

def build(source,out):
    summary=json.loads((source/"summary.json").read_text(encoding="utf-8"))
    assert summary["apk_sha256"]==EXPECTED_SHA,"Unexpected source APK"
    assert summary["archive_complete"] and summary["all_candidates_parsed"],"Incomplete audit"
    out.mkdir(parents=True,exist_ok=True)
    db=out/"original_resources.sqlite"
    if db.exists():db.unlink()
    con=sqlite3.connect(db)
    con.row_factory=sqlite3.Row
    with con:
        con.execute("CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT)")
        con.execute("INSERT INTO metadata VALUES(?,?)",("audit_summary",json.dumps(summary)))
        counts={}
        for table,(schema,columns) in TABLES.items():
            # Table constraints must follow all column definitions.
            columns_schema, sep, constraint = schema.partition(",PRIMARY KEY(")
            definition = columns_schema + ",raw_json TEXT NOT NULL"
            if sep:
                definition += sep + constraint
            con.execute(f"CREATE TABLE {table}({definition})")
            q=f"INSERT INTO {table} VALUES({','.join('?' for _ in range(len(columns)+1))})"
            def data():
                for row in rows(source/f"{table}.jsonl"):
                    yield tuple(json.dumps(row[c],ensure_ascii=False) if isinstance(row.get(c),(dict,list)) else row.get(c) for c in columns)+(json.dumps(row,ensure_ascii=False),)
            con.executemany(q,data())
            counts[table]=con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        for table,key in (("objects","name COLLATE NOCASE"),("objects","type"),("aliases","alias COLLATE NOCASE"),("aliases","entry_id"),("unity_files","name COLLATE NOCASE"),("dependencies","path COLLATE NOCASE"),("archive","path COLLATE NOCASE")):
            con.execute(f"CREATE INDEX idx_{table}_{key.split()[0]} ON {table}({key})")
        expected={"archive":"entries","unity_files":"files","objects":"objects","aliases":"aliases","dependencies":"externals"}
        for table,key in expected.items():
            assert counts[table]==summary["counts"].get(key,0),(table,counts[table],summary["counts"].get(key))
        assert con.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        def query(sql,params=()):
            return [dict(r) for r in con.execute(sql,params)]
        # Keep all matches and their original APK paths. No automatic choice of
        # variants with differing data or runtime bundle selection.
        terms=["jingle_belle","VsScreen","CanvasScaler","ResolutionImageAvatar","UseHighModeOnly"]
        hits={}
        for term in terms:
            pattern="%"+term+"%"
            hits[term]={
                "objects":query("SELECT a.path AS source,o.file_id,o.path_id,o.type,o.name FROM objects o JOIN archive a USING(entry_id) WHERE o.name LIKE ? ORDER BY source,o.path_id",(pattern,)),
                "aliases":query("SELECT a.path AS source,s.alias,s.path_id,s.file_id,s.file_index,s.type FROM aliases s JOIN archive a USING(entry_id) WHERE s.alias LIKE ? ORDER BY source,s.alias",(pattern,)),
                "archive":query("SELECT path,kind FROM archive WHERE path LIKE ? ORDER BY path",(pattern,)),
            }
        # A dependency basename is a search lead, not proof of resolved PPtr.
        def base(path):return str(path or "").replace("\\","/").rstrip("/").rsplit("/",1)[-1].lower()
        by_name=collections.defaultdict(set)
        for f in query("SELECT file_id,name,inner_path FROM unity_files"):
            for name in {base(f["name"]),base(json.loads(f["inner_path"] or "[]")[-1]) if json.loads(f["inner_path"] or "[]") else ""}:
                if name:by_name[name].add(f["file_id"])
        dep_counts=collections.Counter()
        with (out/"dependency_candidates.jsonl").open("w",encoding="utf-8") as f:
            for d in query("SELECT file_id,external_index,path,name,guid FROM dependencies"):
                keys={base(d["path"]),base(d["name"])}-{""}
                matches=sorted(set().union(*(by_name[k] for k in keys)))
                state="unique_basename_candidate" if len(matches)==1 else "ambiguous" if matches else "unmatched"
                dep_counts[state]+=1
                f.write(json.dumps(dict(d,candidate_file_ids=matches,state=state),ensure_ascii=False)+"\n")
        report={"source_sha256":EXPECTED_SHA,"counts":counts,"dependency_name_candidates":dict(dep_counts),"target_hits":hits,"limitations":["Name matches are not runtime selection evidence.","No APK decoding or resource extraction in this stage."]}
        (out/"target_report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        print("RF_RESOURCE_INDEX_RESULT",json.dumps({"counts":counts,"dependency_name_candidates":dict(dep_counts),"target_counts":{k:{t:len(v) for t,v in h.items()} for k,h in hits.items()}}),flush=True)
        for k in terms:
            print("RF_RESOURCE_TARGET",k,json.dumps(hits[k],ensure_ascii=False),flush=True)
    con.close()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    build(a.source,a.out)
