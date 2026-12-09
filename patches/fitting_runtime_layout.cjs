/* Read-only decoder for a known composed-model owner in original IL2CPP.
 * Source: audit_original_training.py, getter 0x32b6434 and node consumers.
 * The object address and pre-pose observation point must be established
 * independently. This decoder does not discover owners or certify timing.
 */
"use strict";

const FITTING_LAYOUT = Object.freeze({
  ownerContainer: 0x10n, containerList: 0x28n,
  listItems: 0x10n, listSize: 0x18n, listVersion: 0x1cn,
  arrayLength: 0x18n, arrayData: 0x20n, pointerSize: 8n,
  nodeName: 0x48n, nodeIndex: 0x54n,
  stringLength: 0x10n, stringData: 0x14n
});

function readFittingListCandidate(read, list) {
  const L = FITTING_LAYOUT;
  const requirePointer = (address, label) => {
    if (typeof address !== "bigint" || address <= 0n || address % 8n !== 0n)
      throw new Error("Invalid " + label + " pointer");
    return address;
  };
  const requireInt = (value, label) => {
    if (!Number.isInteger(value) || value < -2147483648 || value > 2147483647)
      throw new Error("Invalid " + label);
    return value;
  };
  list = requirePointer(list, "list");
  const items = requirePointer(read.pointer(list + L.listItems), "items");
  const size = requireInt(read.i32(list + L.listSize), "size");
  const version = requireInt(read.i32(list + L.listVersion), "version");
  if (size !== 69) throw new Error("Expected exactly 69 observed entries; got " + size);
  const capacity = read.u64(items + L.arrayLength);
  if (typeof capacity !== "bigint" || capacity < BigInt(size) || capacity > 65536n)
    throw new Error("Invalid array capacity");
  const rows = [];
  const addresses = [];
  for (let i = 0; i < size; i++) {
    const node = requirePointer(read.pointer(items + L.arrayData + BigInt(i)*L.pointerSize), "node " + i);
    const nameObject = requirePointer(read.pointer(node + L.nodeName), "name " + i);
    const length = requireInt(read.i32(nameObject + L.stringLength), "name length");
    if (length < 1 || length > 512) throw new Error("Invalid name length at " + i);
    const name = read.utf16(nameObject + L.stringData, length);
    if (typeof name !== "string" || name.length !== length || name.includes("\0"))
      throw new Error("Invalid UTF-16 name at " + i);
    rows.push({name, index: requireInt(read.i32(node + L.nodeIndex), "node index")});
    addresses.push(node);
  }
  // Reject changed list identity, backing array, size, version or row pointers.
  if (read.pointer(list + L.listItems) !== items ||
      read.i32(list + L.listSize) !== size || read.i32(list + L.listVersion) !== version)
    throw new Error("List changed during capture");
  for (let i = 0; i < size; i++) {
    const node = addresses[i];
    if (read.pointer(items + L.arrayData + BigInt(i)*L.pointerSize) !== node ||
        read.i32(node + L.nodeIndex) !== rows[i].index)
      throw new Error("Node changed during capture at " + i);
    const nameObject = requirePointer(read.pointer(node + L.nodeName), "name " + i);
    const length = requireInt(read.i32(nameObject + L.stringLength), "name length");
    if (length !== rows[i].name.length || read.utf16(nameObject + L.stringData, length) !== rows[i].name)
      throw new Error("Name changed during capture at " + i);
  }
  return {kind: "runtime_candidate", timing_verified: false, 
    list: "0x"+list.toString(16), version, rows};
}

function readFittingCandidate(read, owner) {
  const L=FITTING_LAYOUT;
  if (typeof owner !== "bigint" || owner<=0n || owner%8n!==0n) throw Error("Invalid owner pointer");
  const container=read.pointer(owner+L.ownerContainer);
  if (typeof container !== "bigint" || container<=0n || container%8n!==0n) throw Error("Invalid container pointer");
  const list=read.pointer(container+L.containerList);
  const result=readFittingListCandidate(read,list);
  if (read.pointer(owner+L.ownerContainer)!==container || read.pointer(container+L.containerList)!==list)
    throw Error("Owner changed during capture");
  return {...result,owner:"0x"+owner.toString(16)};
}

function discoverListCandidates(read, sizeHits, maxAttempts=25000, maxResults=16) {
  const seen=new Set(), candidates=[];
  let attempted=0,rejected=0,truncated=false;
  for (const hit of sizeHits) {
    if (typeof hit!=="bigint" || hit<FITTING_LAYOUT.listSize || hit%8n!==0n) continue;
    const list=hit-FITTING_LAYOUT.listSize;
    if (seen.has(list)) continue;
    if (attempted>=maxAttempts || candidates.length>=maxResults) {truncated=true;break;}
    seen.add(list);attempted++;
    try {candidates.push(readFittingListCandidate(read,list));}
    catch (_) {rejected++;}
  }
  return {attempted,rejected,truncated,candidates};
}

// Native-realm read-only scan of anonymous writable ranges of the test game.
// No execution hooks and no certification of owner, model or pose timing.
function prioritizeResidentRanges(ranges) {
  // Prefer populated heap mappings, not enormous mostly empty reservations.
  return ranges.filter(r=>r.size>0 && r.rss>0).sort((a,b)=>
    (b.rss/b.size-a.rss/a.size) || (a.size-b.size));
}

// Linux pagemap bit 63: page currently present. No physical frame numbers needed.
function presentPageRuns(bytes, base, pageSize) {
  const view=new DataView(bytes);
  if (view.byteLength%8) throw Error("incomplete pagemap entries");
  const runs=[];
  let start=-1;
  for(let i=0;i<=view.byteLength/8;i++){
    const present=i<view.byteLength/8 && (view.getUint32(i*8+4,true)>>>31)===1;
    if(present && start<0)start=i;
    if(!present && start>=0){
      runs.push({base:"0x"+(base+BigInt(start*pageSize)).toString(16),size:(i-start)*pageSize});
      start=-1;
    }
  }
  return runs;
}

function presentRanges(ranges) {
  const f=new File("/proc/self/pagemap","rb"), page=Process.pageSize;
  const result=[];
  try {
    for(const r of ranges){
      const base=BigInt(r.base), count=Math.floor(r.size/page);
      for(let i=0;i<count;i+=131072){
        const n=Math.min(131072,count-i), address=base+BigInt(i*page);
        f.seek(Number(address/BigInt(page)*8n),File.SEEK_SET);
        const bytes=f.readBytes(n*8);
        if(bytes.byteLength!==n*8)throw Error("short pagemap read");
        for(const row of presentPageRuns(bytes,address,page)){
          const prev=result[result.length-1];
          if(prev && BigInt(prev.base)+BigInt(prev.size)===BigInt(row.base))prev.size+=row.size;
          else result.push({...row,rss:row.size});
        }
      }
    }
  }finally{f.close();}
  return result;
}

function scanFittingLists(resident, expected) {
  const source=prioritizeResidentRanges(resident);
  let ranges,mode="present_pages",pagemapError=null;
  try {
    ranges=presentRanges(source);
    if(!ranges.length)throw Error("no present pages reported");
  }catch(e){
    mode="fallback_dense_ranges";pagemapError=String(e);
    ranges=source.map(r=>({...r,size:Math.min(r.size,128*1024*1024)}));
  }
  const names=new Set(expected||[]);
  const budget=2*1024*1024*1024,chunk=2*1024*1024;
  const read=fridaReadAdapter(),candidates=[],seen=new Set(),coverage=[];
  const anchor="MacroKunaiOfWindStrip-Node16";
  const pattern=Array.from(anchor,c=>c.charCodeAt(0).toString(16).padStart(2,"0")+" 00").join(" ");
  let scanned=0,failed=0,attempted=0,rejected=0,hitLimit=false,anchorHits=0,exact=false;
  for(const r of ranges){
    if(scanned>=budget||hitLimit||exact)break;
    let done=0;
    for(let offset=0;offset<r.size&&scanned<budget;offset+=chunk){
      const length=Math.min(chunk,r.size-offset,budget-scanned);
      scanned+=length;done+=length;
      const base=ptr(r.base).add(offset);
      try {
        anchorHits+=Memory.scanSync(base,Math.min(length+pattern.split(" ").length-1,r.size-offset),pattern).length;
        for(const match of Memory.scanSync(base,length,"45 00 00 00")){
          const address=BigInt(match.address.toString());
          if(address%8n!==0n)continue;
          const list=address-FITTING_LAYOUT.listSize;
          if(seen.has(list))continue;
          if(attempted>=250000){hitLimit=true;break;}
          seen.add(list);attempted++;
          try {
            const row=readFittingListCandidate(read,list);
            const observed=new Set(row.rows.map(n=>n.name));
            if(names.size===69&&observed.size===69&&[...observed].every(n=>names.has(n))){
              candidates.push(row);exact=true;break;
            }
            if(candidates.length<16)candidates.push(row);
          }catch(_){rejected++;}
        }
      }catch(_){failed++;}
      if(hitLimit||exact)break;
    }
    coverage.push({base:r.base,size:r.size,scanned:done});
  }
  const eligible=ranges.reduce((n,r)=>n+r.size,0);
  return {kind:"bounded_list_discovery",mode,pagemap_error:pagemapError,
    scanned_bytes:scanned,eligible_bytes:eligible,
    original_virtual_bytes:source.reduce((n,r)=>n+r.size,0),
    resident_bytes:source.reduce((n,r)=>n+r.rss,0),
    anchor_name:anchor,anchor_hits:anchorHits,exact_match_early_stop:exact,
    failed_chunks:failed,hit_limit:hitLimit,attempted,rejected,
    truncated:mode!=="present_pages"||scanned<eligible||hitLimit||failed>0,
    coverage,candidates};
}

function fridaReadAdapter() {
  const at = address => ptr("0x"+address.toString(16));
  return {
    pointer: address => BigInt(at(address).readPointer().toString()),
    i32: address => at(address).readS32(),
    u64: address => BigInt(at(address).readU64().toString()),
    utf16: (address,length) => at(address).readUtf16String(length)
  };
}

if (typeof module !== "undefined" && module.exports)
  module.exports = {readFittingCandidate, readFittingListCandidate, discoverListCandidates, prioritizeResidentRanges, presentPageRuns, FITTING_LAYOUT};
if (typeof rpc !== "undefined")
  rpc.exports = {readcandidate: owner => readFittingCandidate(fridaReadAdapter(), BigInt(owner)), discover: scanFittingLists};
