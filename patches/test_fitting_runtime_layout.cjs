"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {readFittingCandidate: capture, FITTING_LAYOUT:L} = require("./fitting_runtime_layout.cjs");

function fixture() {
  const mem = new Map(), owner = 0x1000n, container = 0x2000n, list = 0x3000n, items = 0x4000n;
  const set = (p,v) => mem.set(p,v);
  const get = p => { if (!mem.has(p)) throw Error("unmapped " + p); return mem.get(p); };
  const read = {pointer:get, i32:get, u64:get, utf16:get};
  set(owner+L.ownerContainer,container); set(container+L.containerList,list);
  set(list+L.listItems,items); set(list+L.listSize,69); set(list+L.listVersion,7);
  set(items+L.arrayLength,96n);
  const expected = [];
  for (let i=0;i<69;i++) {
    const node = 0x10000n+BigInt(i)*0x100n, name = 0x30000n+BigInt(i)*0x100n;
    const label = "node_"+String(68-i).padStart(2,"0");
    const index = i === 1 ? -1 : (i*3)%69;
    set(items+L.arrayData+BigInt(i)*8n,node); set(node+L.nodeName,name);
    set(node+L.nodeIndex,index); set(name+L.stringLength,label.length); set(name+L.stringData,label);
    expected.push({name:label,index});
  }
  return {read,set,owner,list,items,expected};
}
test("preserves observed order and raw indices including non-permutation", () => {
  const f=fixture(), result=capture(f.read,f.owner);
  assert.deepEqual(result.rows,f.expected);
  assert.equal(result.kind,"runtime_candidate");
  assert.equal(result.timing_verified,false);
});
test("rejects wrong observed count", () => {
  const f=fixture(); f.set(f.list+L.listSize,68);
  assert.throws(()=>capture(f.read,f.owner),/exactly 69/);
});
test("rejects insufficient capacity", () => {
  const f=fixture(); f.set(f.items+L.arrayLength,68n);
  assert.throws(()=>capture(f.read,f.owner),/capacity/);
});
test("rejects null node", () => {
  const f=fixture(); f.set(f.items+L.arrayData,0n);
  assert.throws(()=>capture(f.read,f.owner),/node 0 pointer/);
});
test("rejects list version change", () => {
  const f=fixture(), get=f.read.i32; let reads=0;
  f.read.i32=p=>p===f.list+L.listVersion ? 7+reads++ : get(p);
  assert.throws(()=>capture(f.read,f.owner),/List changed/);
});
test("rejects index changed during capture", () => {
  const f=fixture(), get=f.read.i32; let reads=0;
  f.read.i32=p=>p===0x10000n+L.nodeIndex ? reads++ : get(p);
  assert.throws(()=>capture(f.read,f.owner),/Node changed/);
});
test("rejects invalid string length", () => {
  const f=fixture(); f.set(0x30000n+L.stringLength,513);
  assert.throws(()=>capture(f.read,f.owner),/name length/);
});
test("preserves duplicate names as evidence", () => {
  const f=fixture(); f.set(0x30100n+L.stringData,f.expected[0].name);
  assert.equal(capture(f.read,f.owner).rows[1].name,f.expected[0].name);
});

test("discovers an aligned list without a known owner", () => {
  const f=fixture(), {discoverListCandidates}=require("./fitting_runtime_layout.cjs");
  const result=discoverListCandidates(f.read,[0x7003n,0x7018n,f.list+L.listSize,f.list+L.listSize]);
  assert.equal(result.attempted,2);
  assert.equal(result.rejected,1);
  assert.equal(result.candidates.length,1);
  assert.deepEqual(result.candidates[0].rows,f.expected);
  assert.equal(result.candidates[0].timing_verified,false);
});
test("enforces search attempt limit", () => {
  const f=fixture(), {discoverListCandidates}=require("./fitting_runtime_layout.cjs");
  const result=discoverListCandidates(f.read,[0x7018n,f.list+L.listSize],1);
  assert.equal(result.attempted,1);
  assert.equal(result.truncated,true);
  assert.equal(result.candidates.length,0);
});

test("prioritizes dense resident ranges and excludes empty reservations", () => {
  const {prioritizeResidentRanges}=require("./fitting_runtime_layout.cjs");
  const rows=[{base:"huge",size:100000,rss:10},{base:"empty",size:100,rss:0},
    {base:"dense",size:100,rss:100},{base:"middle",size:200,rss:100}];
  assert.deepEqual(prioritizeResidentRanges(rows).map(r=>r.base),["dense","middle","huge"]);
});

test("pagemap includes present pages only and coalesces adjacent pages",()=>{
  const {presentPageRuns}=require("./fitting_runtime_layout.cjs");
  const buffer=new ArrayBuffer(6*8),view=new DataView(buffer);
  for(const i of [1,2,4])view.setUint32(i*8+4,0x80000000,true);
  view.setUint32(5*8+4,0x40000000,true);
  assert.deepEqual(presentPageRuns(buffer,0x1000n,4096),
    [{base:"0x2000",size:8192},{base:"0x5000",size:4096}]);
});

test("class names stop at the first NUL instead of decoding adjacent metadata", () => {
  const {boundedAsciiName}=require("./fitting_runtime_layout.cjs");
  const bytes=Buffer.from("ILLIPBFOIJK\0PJJOHIPIIKI\0");
  assert.equal(boundedAsciiName(i=>bytes[i]),"ILLIPBFOIJK");
  assert.equal(boundedAsciiName(i=>255),null);
  assert.equal(boundedAsciiName(i=>65,4),null);
});
