#!/usr/bin/env python3
"""Validate complete build-time audio (or the explicitly partial local test)."""
import argparse,collections,hashlib,json,re,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--partial',action='store_true');a=p.parse_args()
cat=json.loads((R/'analysis/audio_source_catalog.json').read_text());entries=cat['entries'];unique={e['sha256']:e for e in entries}
assert len(entries)==1564 and len(unique)==1429 and len(set(e['name'] for e in entries))==1246
assert collections.Counter(e['mode'] for e in entries)=={2:12,7:405,11:54,15:1093}
assert all(e['file']==f"audio/original/{e['sha256']}.ogg" and e['samples']>0 and e['rate']>0 for e in entries)
idx=json.loads((R/'assets/data/audio_index.json').read_text());paths={e['file'] for e in entries}|{'audio/menu.mp3'}
assert set(idx['names'].values())<=paths
for move,cues in idx['moves'].items():
 for cue in cues:
  assert cue['paths'] and set(cue['paths'])<=paths and 0<=cue['volume']<=1
  assert cue['event'] in ('','Strike','AnimationStart','AnimationEnd') and (cue['event'] or cue['frame'] is not None)
assert set(idx['stage_music'].values())<=paths
assert all(set(v)<=paths for v in idx['arena_music'].values())
report=json.loads((R/('analysis/audio_decode_report.json' if a.partial else 'assets/data/audio_complete.json')).read_text())
assert not report['errors']
if not a.partial:assert report['complete'] and set(report['decoded'])==set(unique)
else:assert len(report['decoded'])==15 and collections.Counter(x['mode'] for x in report['decoded'].values())=={2:12,11:3}
for h,meta in report['decoded'].items():
 e=unique[h];file=R/'assets'/e['file'];assert file.is_file() and file.stat().st_size==meta['bytes']
 assert hashlib.sha256(file.read_bytes()).hexdigest()==meta['sha256']
 if not a.partial and 'frames' in meta:
  assert meta['frames']==e['samples'] and meta['mode']==e['mode'] and 0<=meta['peak']<100, (h,meta)
 with file.open('rb') as f:assert f.read(4)==b'OggS'
 if a.partial:
  info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',file]))['streams'][0]
  assert int(info['sample_rate'])==e['rate'] and int(info['channels'])==e['channels']
  assert abs(float(info['duration'])-e['samples']/e['rate'])<0.20
assert (R/'assets/audio/menu.mp3').is_file()
print(f'OK: {len(entries)} source objects, {len(unique)} unique FSB banks, {len(report["decoded"])} verified Ogg files; partial={a.partial}; Rust execution not tested')
