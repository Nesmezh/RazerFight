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

function scanFittingLists(resident) {
  const ranges=prioritizeResidentRanges(resident);
  const budget=768*1024*1024,chunk=1024*1024,perRange=64*1024*1024;
  const read=fridaReadAdapter(), candidates=[], seen=new Set();
  let scanned=0,failed=0,attempted=0,rejected=0,hitLimit=false;
  const coverage=[];
  for (const r of ranges) {
    if (scanned>=budget || hitLimit) break;
    let done=0;
    for (let offset=0;offset<Math.min(r.size,perRange) && scanned<budget;offset+=chunk) {
      const length=Math.min(chunk,r.size-offset,perRange-offset,budget-scanned);
      scanned+=length;done+=length;
      try {
        for (const match of Memory.scanSync(ptr(r.base).add(offset),length,"45 00 00 00")) {
          const address=BigInt(match.address.toString());
          if (address%8n!==0n) continue;
          const list=address-FITTING_LAYOUT.listSize;
          if (seen.has(list)) continue;
          if (attempted>=100000 || candidates.length>=32) {hitLimit=true;break;}
          seen.add(list);attempted++;
          try {candidates.push(readFittingListCandidate(read,list));}
          catch (_) {rejected++;}
        }
      } catch (_) {failed++;}
      if (hitLimit) break;
    }
    coverage.push({base:r.base,size:r.size,rss:r.rss,scanned:done});
  }
  return {kind:"bounded_list_discovery",scanned_bytes:scanned,
    eligible_bytes:ranges.reduce((n,r)=>n+r.size,0),
    resident_bytes:ranges.reduce((n,r)=>n+r.rss,0),
    failed_chunks:failed,hit_limit:hitLimit,attempted,rejected,
    truncated:hitLimit||coverage.some(r=>r.scanned<r.size)||coverage.length<ranges.length,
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
  module.exports = {readFittingCandidate, readFittingListCandidate, discoverListCandidates, prioritizeResidentRanges, FITTING_LAYOUT};
if (typeof rpc !== "undefined")
  rpc.exports = {readcandidate: owner => readFittingCandidate(fridaReadAdapter(), BigInt(owner)), discover: scanFittingLists};
