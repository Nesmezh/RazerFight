#!/usr/bin/env python3
"""Catalog original APK files, Unity bundles, serialized objects and references.
Read-only. No asset extraction, no APK rebuild. JSONL records are joinable by IDs.
"""
import argparse
import collections
import gc
import hashlib
import json
import re
import struct
import zipfile
from pathlib import Path, PurePosixPath

MAGICS = (b"UnityFS", b"UnityRaw", b"UnityWeb", b"UnityArchive")
EXT = (".assets", ".bundle", ".unity3d", ".assetbundle")

def serialized_header(head, size):
    if len(head) < 20:
        return False
    metadata, length, version, offset = struct.unpack_from(">IIII", head)
    if not 5 <= version <= 40:
        return False
    if version >= 22:
        if len(head) < 48:
            return False
        metadata, length, offset = struct.unpack_from(">IQQ", head, 20)
    return length == size and 0 < metadata <= size and 16 <= offset <= size

def classify(name, head, size):
    for magic in MAGICS:
        if head.startswith(magic + b"\0"):
            return magic.decode("ascii")
    if serialized_header(head, size):
        return "SerializedFile"
    base = PurePosixPath(name).name
    if name.startswith("assets/") and (
        base.lower().endswith(EXT) or re.fullmatch(r"level\d+|[0-9a-fA-F]{32,64}", base)
        or base in ("globalgamemanagers", "globalgamemanagers.assets", "resources.assets")
    ):
        return "named_candidate"
    return "other"

def emit(handle, row):
    handle.write(json.dumps(row, ensure_ascii=False, default=str, sort_keys=True) + "\n")

def digest_stream(stream):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(block)
    return h.hexdigest()

def walk_files(env):
    seen = set()
    def descend(name, obj, parent):
        if id(obj) in seen:
            return
        seen.add(id(obj))
        here = parent + [str(name)]
        yield here, obj
        children = getattr(obj, "files", None)
        if isinstance(children, dict):
            for key, child in children.items():
                yield from descend(key, child, here)
    for name, obj in env.files.items():
        yield from descend(name, obj, [])

def self_test():
    assert classify("assets/no-extension", b"UnityFS\0", 8) == "UnityFS"
    assert classify("assets/a.odd", b"UnityRaw\0", 9) == "UnityRaw"
    assert classify("assets/a.odd", b"UnityWeb\0", 9) == "UnityWeb"
    assert classify("assets/a.odd", b"UnityArchive\0", 13) == "UnityArchive"
    assert classify("assets/a.bundle", b"unknown", 7) == "named_candidate"
    assert classify("assets/a.png", b"\x89PNG", 4) == "other"
    head = struct.pack(">IIII", 32, 256, 17, 64) + b"\0"*32
    assert classify("assets/x", head, 256) == "SerializedFile"
    head = struct.pack(">IIII", 0, 0, 22, 0)+b"\0"*4+struct.pack(">IQQQ",32,256,64,0)
    assert classify("assets/x", head, 256) == "SerializedFile"
    assert classify("assets/x", head, 255) == "other"
    print("RF_BUNDLE_CLASSIFICATION_SELF_TEST_OK", flush=True)

def audit(apk, out):
    import UnityPy
    out.mkdir(parents=True, exist_ok=True)
    counts = collections.Counter()
    types = collections.Counter()
    kinds = collections.Counter()
    errors = collections.Counter()
    with apk.open("rb") as f:
        apk_sha = digest_stream(f)
    with zipfile.ZipFile(apk) as z, \
        (out/"archive.jsonl").open("w", encoding="utf-8") as archive, \
        (out/"unity_files.jsonl").open("w", encoding="utf-8") as files, \
        (out/"objects.jsonl").open("w", encoding="utf-8") as objects, \
        (out/"aliases.jsonl").open("w", encoding="utf-8") as aliases, \
        (out/"dependencies.jsonl").open("w", encoding="utf-8") as deps, \
        (out/"errors.jsonl").open("w", encoding="utf-8") as err:
        def issue(stage, entry, exc, **extra):
            errors[stage] += 1
            emit(err, dict(stage=stage, entry=entry, error=repr(exc), **extra))
        for index, info in enumerate(z.infolist()):
            if info.is_dir():
                counts["directories"] += 1
                continue
            entry = info.filename
            counts["entries"] += 1
            row = dict(entry_id=index, path=entry, bytes=info.file_size,
                       compressed_bytes=info.compress_size, crc32=f"{info.CRC:08x}")
            try:
                with z.open(info) as f:
                    head = f.read(64)
                    h = hashlib.sha256(head)
                    for block in iter(lambda:f.read(1024*1024), b""):
                        h.update(block)
                row["sha256"] = h.hexdigest()
                counts["hashed_entries"] += 1
            except Exception as e:
                issue("archive_read", entry, e, entry_id=index)
                row["status"] = "read_failed"
                emit(archive, row)
                continue
            kind = classify(entry, head, info.file_size)
            row["kind"] = kind
            kinds[kind] += 1
            if kind == "other":
                row["status"] = "inventoried_non_candidate"
                emit(archive, row)
                continue
            counts["candidates"] += 1
            if kind.startswith("Unity"):
                counts["signature_bundles"] += 1
            env = None
            try:
                env = UnityPy.load(z.read(info))
                local = collections.Counter()
                file_ids = {}
                for inner, obj in walk_files(env):
                    file_id = f"{index}:{len(file_ids)}"
                    file_ids[id(obj)] = file_id
                    obj_map = getattr(obj, "objects", None)
                    ext = getattr(obj, "externals", None) or []
                    emit(files, dict(entry_id=index, file_id=file_id, inner_path=inner,
                                     type=type(obj).__name__, name=str(getattr(obj,"name","")),
                                     unity_version=str(getattr(obj,"unity_version","")),
                                     objects=len(obj_map) if isinstance(obj_map,dict) else 0,
                                     externals=len(ext)))
                    local["files"] += 1
                    for ordinal, external in enumerate(ext, 1):
                        emit(deps, dict(entry_id=index,file_id=file_id,external_index=ordinal,
                                        path=str(getattr(external,"path","")),
                                        name=str(getattr(external,"name","")),
                                        guid=str(getattr(external,"guid","")),
                                        type=str(getattr(external,"type",""))))
                        local["externals"] += 1
                    if not isinstance(obj_map,dict):
                        continue
                    local["serialized_files"] += 1
                    for path_id, reader in obj_map.items():
                        cls = reader.type.name
                        item = dict(entry_id=index,file_id=file_id,path_id=path_id,type=cls,
                                    byte_size=getattr(reader,"byte_size",None))
                        try:
                            name = reader.peek_name()
                            if isinstance(name,str):
                                item["name"] = name
                                local["named_objects"] += 1
                        except Exception as e:
                            local["name_read_failures"] += 1
                            issue("object_name",entry,e,file_id=file_id,path_id=path_id,type=cls)
                        emit(objects,item)
                        local["objects"] += 1
                        types[cls] += 1
                try:
                    for key, pointer in env.container.items():
                        # PPtrs can be external; keep the serialized target even when unresolved.
                        target = dict(entry_id=index,alias=str(key),
                                      path_id=getattr(pointer,"path_id",None),
                                      file_index=getattr(pointer,"file_id",None))
                        try:
                            reader = pointer.get_obj() if hasattr(pointer,"get_obj") else pointer
                            if reader is not None:
                                target["path_id"] = getattr(reader,"path_id",target["path_id"])
                                target["file_id"] = file_ids.get(id(getattr(reader,"assets_file",None)))
                                target["type"] = getattr(getattr(reader,"type",None),"name",None)
                        except Exception as e:
                            issue("alias_resolve",entry,e,alias=str(key))
                        emit(aliases,target)
                        local["aliases"] += 1
                except Exception as e:
                    issue("container",entry,e)
                row["counts"] = dict(local)
                if local["files"] and (local["serialized_files"] or kind.startswith("Unity")):
                    row["status"] = "parsed"
                    counts["parsed_candidates"] += 1
                else:
                    row["status"] = "unrecognized_candidate"
                    counts["unrecognized_candidates"] += 1
                for key,val in local.items():
                    counts[key] += val
            except Exception as e:
                row["status"] = "parse_failed"
                counts["failed_candidates"] += 1
                issue("unity_parse",entry,e,entry_id=index)
            finally:
                del env
                gc.collect()
            emit(archive,row)
            if counts["candidates"] % 25 == 0:
                print("RF_BUNDLE_PROGRESS", json.dumps(dict(counts),sort_keys=True),flush=True)
    summary = dict(schema=1, apk=apk.name, apk_sha256=apk_sha, counts=dict(counts),
                   kinds=dict(kinds), object_types=dict(types), errors=dict(errors),
                   archive_complete=counts["entries"]==counts["hashed_entries"],
                   candidates_accounted=counts["candidates"]==counts["parsed_candidates"]+counts["failed_candidates"]+counts["unrecognized_candidates"],
                   all_candidates_parsed=counts["candidates"]==counts["parsed_candidates"],
                   limitations=["Only files inside this APK are cataloged.",
                                "Opaque, encrypted or nested non-Unity archives are listed but not decoded.",
                                "External dependencies are listed, not guaranteed resolved.",
                                "Object names and aliases are evidence, not proof of semantic identity."])
    (out/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("RF_BUNDLE_AUDIT_RESULT",json.dumps(summary,sort_keys=True),flush=True)
    if not summary["archive_complete"] or not summary["candidates_accounted"] or not counts["signature_bundles"]:
        raise RuntimeError("Archive coverage or Unity signature invariant failed")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--apk",type=Path)
    p.add_argument("--out",type=Path)
    p.add_argument("--self-test",action="store_true")
    args=p.parse_args()
    if args.self_test:
        self_test()
    if args.apk and args.out:
        audit(args.apk,args.out)
    elif not args.self_test:
        p.error("--apk and --out are required")
