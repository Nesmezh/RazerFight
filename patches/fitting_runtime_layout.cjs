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

function readFittingListCandidate(read, list, nameOffset=FITTING_LAYOUT.nodeName, expectedSize=69) {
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
  if (size !== expectedSize || size<1 || size>69) throw new Error("Expected exactly "+expectedSize+" observed entries; got " + size);
  const capacity = read.u64(items + L.arrayLength);
  if (typeof capacity !== "bigint" || capacity < BigInt(size) || capacity > 65536n)
    throw new Error("Invalid array capacity");
  const rows = [];
  const addresses = [];
  for (let i = 0; i < size; i++) {
    const node = requirePointer(read.pointer(items + L.arrayData + BigInt(i)*L.pointerSize), "node " + i);
    const nameObject = requirePointer(read.pointer(node + nameOffset), "name " + i);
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
    const nameObject = requirePointer(read.pointer(node + nameOffset), "name " + i);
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

// IL2CPP class names are NUL-terminated ASCII. A fixed-size CString read
// is not a valid equality check: Frida may decode NUL as a replacement char.
function boundedAsciiName(readByte, limit=128) {
  let out="";
  for(let i=0;i<limit;i++){
    const b=readByte(i);
    if(b===0)return out.length?out:null;
    if(!Number.isInteger(b)||b<32||b>126)return null;
    out+=String.fromCharCode(b);
  }
  return null;
}

// Follow actual managed string references instead of guessing the list address.
function inspectNamedAnchor(ranges, anchor) {
  const pattern=Array.from(anchor,c=>c.charCodeAt(0).toString(16).padStart(2,"0")+" 00").join(" ");
  const read=fridaReadAdapter(), strings=[], nodes=[], assumed=[], referenceClasses=[], offsets=new Set();
  const hex=v=>"0x"+v.toString(16);
  const knownStrings=new Set(), knownNodes=new Set(), classRefs=new Set();
  let failed=0,rawHits=0,referenceHits=0;
  // Inspect the candidate Il2CppClass parent chain at +0x58. This
  // is runtime evidence, not a declaration of the original class hierarchy.
  function ancestry(obj) {
    const chain=[],seen=new Set();
    try {
      let k=read.pointer(obj);
      for(let i=0;i<12 && k>0n && k%8n===0n && !seen.has(k);i++){
        seen.add(k);
        const name=read.pointer(k+0x10n);
        const label=boundedAsciiName(j=>ptr(hex(name+BigInt(j))).readU8());
        if(!label)break;
        chain.push(label);
        k=read.pointer(k+0x58n);
      }
    }catch(_){}
    return chain;
  }
  function klassName(obj) {
    try {
      const k=read.pointer(obj);
      if(k===0n || k%8n!==0n)return null;
      const name=read.pointer(k+0x10n);
      if(name===0n)return null;
      return boundedAsciiName(i=>ptr(hex(name+BigInt(i))).readU8());
    }catch(_){return null;}
  }
  function search(pattern,callback) {
    for(const r of ranges) {
      for(let offset=0;offset<r.size;offset+=2*1024*1024){
        const length=Math.min(2*1024*1024,r.size-offset);
        const overlap=Math.min(pattern.split(" ").length-1,r.size-offset-length);
        try {
          for(const m of Memory.scanSync(ptr(r.base).add(offset),length+overlap,pattern)){
            const address=BigInt(m.address.toString());
            if(address>=BigInt(r.base)+BigInt(offset+length))continue;
            callback(address);
          }
        }catch(_){failed++;}
      }
    }
  }
  search(pattern,address=>{
    rawHits++;
    const obj=address-FITTING_LAYOUT.stringData;
    if(obj<=0n || obj%8n!==0n || knownStrings.has(obj))return;
    try {
      if(read.i32(obj+FITTING_LAYOUT.stringLength)!==anchor.length ||
         read.utf16(address,anchor.length)!==anchor)return;
      if(ptr(hex(address+BigInt(anchor.length*2))).readU16()!==0)return;
      const klass=klassName(obj);
      knownStrings.add(obj);
      strings.push({address:hex(obj),klass});
    }catch(_){}
  });
  // Restrict pointer scans to validated string-shaped objects. Scan only once
  // per pointer; preserve even non-String class results for layout diagnosis.
  const limited=strings.slice(0,32);
  for(const s of limited){
    const value=BigInt(s.address);
    const bytes=Array.from({length:8},(_,i)=>Number((value>>BigInt(8*i))&255n).toString(16).padStart(2,"0")).join(" ");
    search(bytes,hit=>{
      if(hit%8n!==0n)return;
      referenceHits++;
      for(let off=0x10n;off<=0x100n;off+=8n){
        const obj=hit-off;
        if(obj<=0n)continue;
        const key=hex(obj)+":"+hex(off);
        if(knownNodes.has(key))continue;
        const klass=klassName(obj);
        if(klass && /^[A-Z]{11}$/.test(klass) && referenceClasses.length<96 && !classRefs.has(key)){
          classRefs.add(key);
          referenceClasses.push({address:hex(obj),klass,name_offset:hex(off),string:s.address,
            ancestry:ancestry(obj)});
        }
        if(klass==="ILLIPBFOIJK" || (off===FITTING_LAYOUT.nodeName && klass && ancestry(obj).includes("ILLIPBFOIJK"))){
          try {
            const index=read.i32(obj+FITTING_LAYOUT.nodeIndex);
            knownNodes.add(key);offsets.add(Number(off));
            nodes.push({address:hex(obj),klass,name_offset:hex(off),index,string:s.address});
          }catch(_){}
        }else if(off===FITTING_LAYOUT.nodeName && klass && assumed.length<32){
          assumed.push({address:hex(obj),klass,name_offset:hex(off)});
        }
      }
    });
  }
  return {anchor,raw_hits:rawHits,string_objects:strings,reference_hits:referenceHits,
    typed_nodes:nodes,typed_name_offsets:[...offsets],assumed_offset_classes:assumed,reference_classes:referenceClasses,
    failed_chunks:failed,truncated:strings.length>limited.length};
}

// Follow a verified typed node to its backing array, then to List._items.
function anchoredListCandidates(ranges,evidence,expected) {
  const read=fridaReadAdapter(),L=FITTING_LAYOUT,names=new Set(expected||[]);
  const hex=v=>"0x"+v.toString(16);
  const pattern=v=>Array.from({length:8},(_,i)=>Number((v>>BigInt(8*i))&255n).toString(16).padStart(2,"0")).join(" ");
  let failed=0,scans=0,backrefs=0;
  function* refs(v){
    scans++;
    for(const r of ranges){
      for(let off=0;off<r.size;off+=2*1024*1024){
        const n=Math.min(2*1024*1024,r.size-off);
        let matches;
        try{matches=Memory.scanSync(ptr(r.base).add(off),Math.min(n+7,r.size-off),pattern(v));}
        catch(_){failed++;continue;}
        for(const m of matches){
          const h=BigInt(m.address.toString());
          if(h%8n===0n&&h<BigInt(r.base)+BigInt(off+n))yield h;
        }
      }
    }
  }
  const triedArrays=new Set(),triedLists=new Set(),matches=[],partial=[],partialLists=[];
  function classChain(obj){
    const chain=[],seen=new Set();
    try{
      let k=read.pointer(obj);
      for(let i=0;i<12&&k>0n&&k%8n===0n&&!seen.has(k);i++){
        seen.add(k);
        const n=read.pointer(k+0x10n);
        const name=boundedAsciiName(j=>ptr(hex(n+BigInt(j))).readU8());
        if(!name)break;
        chain.push(name);
        k=read.pointer(k+0x58n);
      }
    }catch(_){}
    return chain;
  }
  const anchors=[...evidence.typed_nodes,...evidence.reference_classes.filter(n=>
    n.klass==="PJJOHIPIIKI" && n.name_offset==="0x48")];
  const unique=new Map(anchors.map(n=>[n.address,n]));
  for(const node of [...unique.values()].slice(0,4)){
    const address=BigInt(node.address),nameOffset=BigInt(node.name_offset);
    const klass=read.pointer(address);
    const verifiedNodeType=evidence.typed_nodes.some(n=>n.address===node.address);
    for(const hit of refs(address)){
      backrefs++;
      if(backrefs>256)return {matches,partial,partialLists,scans,backrefs,failed,truncated:true};
      for(let i=0;i<69;i++){
        const array=hit-L.arrayData-BigInt(i)*8n;
        if(array<=0n||triedArrays.has(array))continue;
        let capacity,observed=[];
        // Accept mixed runtime classes; prove an array by independently
        // decoding several original names rather than identical class pointers.
        try{
          capacity=read.u64(array+L.arrayLength);
          if(capacity<=BigInt(i)||capacity>65536n)continue;
          for(let j=0;j<Math.min(Number(capacity),69);j++){
            try{
              const n=read.pointer(array+L.arrayData+BigInt(j)*8n);
              if(n<=0n||n%8n!==0n)continue;
              const s=read.pointer(n+nameOffset);
              const len=read.i32(s+L.stringLength);
              if(len<1||len>128)continue;
              const label=read.utf16(s+L.stringData,len);
              if(names.has(label))observed.push({position:j,name:label});
            }catch(_){}
          }
          if(observed.length<2||!observed.some(r=>r.position===i&&r.name===evidence.anchor))continue;
        }catch(_){continue;}
        triedArrays.add(array);
        if(triedArrays.size>16)return {matches,partial,partialLists,scans,backrefs,failed,truncated:true};
        const detail={array:hex(array),capacity:Number(capacity),anchor_node:node.address,
          anchor_class:node.klass,verified_node_type:verifiedNodeType,observed,lists:[]};
        partial.push(detail);
        for(const ref of refs(array)){
          const list=ref-L.listItems;
          if(list<=0n||triedLists.has(list))continue;
          triedLists.add(list);
          try{
            const count=read.i32(list+L.listSize);
            if(count<=0||BigInt(count)>capacity)continue;
            detail.lists.push({address:hex(list),count,version:read.i32(list+L.listVersion)});
            // Do not interpret +0x54 as an animation index on a class
            // that has not been linked to the known node type.
            if(![2,4,6,63,69].includes(count)||!verifiedNodeType)continue;
            // Do not mistake unrelated structures for a managed list.
            const listClass=classChain(list)[0]||"";
            if(!/^List(?:`1)?$/.test(listClass))continue;
            let typed=true;
            for(let j=0;j<count;j++){
              const n=read.pointer(array+L.arrayData+BigInt(j)*8n);
              if(!classChain(n).includes("ILLIPBFOIJK")){typed=false;break;}
            }
            if(!typed)continue;
            const row=readFittingListCandidate(read,list,nameOffset,count);
            const observedNames=new Set(row.rows.map(n=>n.name));
            if(observedNames.size===count&&[...observedNames].every(n=>names.has(n))){
              partialLists.push({...row,kind:"runtime_sublist",count,
                list_class:listClass,anchor_node:node.address,anchor_class:node.klass});
            }
            if(names.size===69&&observedNames.size===69&&[...observedNames].every(n=>names.has(n))){
              matches.push({...row,observed_name_offset:hex(nameOffset),anchor_node:node.address});
              return {matches,partial,partialLists,scans,backrefs,failed,truncated:false};
            }
          }catch(_){}
        }
      }
    }
  }
  return {matches,partial,partialLists,scans,backrefs,failed,truncated:false};
}

// Read only instances of classes already observed in a validated model list.
// This avoids rescanning the entire heap once per common managed string.
function findMissingTypedNodes(ranges,sublists,evidence,expected){
  const read=fridaReadAdapter(),L=FITTING_LAYOUT;
  const hex=v=>"0x"+v.toString(16);
  const known=new Set(sublists.flatMap(s=>s.rows.map(r=>r.name)));
  const missing=new Set(expected.filter(n=>!known.has(n)));
  const classes=new Map(),rows=[],seen=new Set();
  function addClass(k){
    if(k<=0n||k%8n!==0n||classes.has(k))return;
    try{
      const p=read.pointer(k+0x10n);
      const label=boundedAsciiName(i=>ptr(hex(p+BigInt(i))).readU8());
      if(label)classes.set(k,label);
    }catch(_){}
  }
  for(const s of sublists){
    try{
      const items=read.pointer(BigInt(s.list)+L.listItems);
      for(let i=0;i<s.rows.length;i++){
        const node=read.pointer(items+L.arrayData+BigInt(i)*8n);
        let k=read.pointer(node);
        for(let j=0;j<8&&k>0n;j++){
          addClass(k);
          if(classes.get(k)==="ILLIPBFOIJK")break;
          k=read.pointer(k+0x58n);
        }
      }
    }catch(_){}
  }
  for(const n of evidence?.typed_nodes||[]){
    try{addClass(read.pointer(BigInt(n.address)));}catch(_){}
  }
  let failed=0,attempted=0;
  for(const [klass,label] of classes){
    const pattern=Array.from({length:8},(_,i)=>Number((klass>>BigInt(8*i))&255n).toString(16).padStart(2,"0")).join(" ");
    for(const r of ranges){
      for(let off=0;off<r.size;off+=2*1024*1024){
        const len=Math.min(2*1024*1024,r.size-off);
        let hits;
        try{hits=Memory.scanSync(ptr(r.base).add(off),Math.min(len+7,r.size-off),pattern);}
        catch(_){failed++;continue;}
        for(const hit of hits){
          const a=BigInt(hit.address.toString());
          if(a%8n!==0n||a>=BigInt(r.base)+BigInt(off+len)||seen.has(a))continue;
          seen.add(a);attempted++;
          try{
            const name=read.pointer(a+L.nodeName);
            const size=read.i32(name+L.stringLength);
            if(size<1||size>64)continue;
            const value=read.utf16(name+L.stringData,size);
            if(!missing.has(value))continue;
            const index=read.i32(a+L.nodeIndex);
            if(read.pointer(a)!==klass||read.pointer(a+L.nodeName)!==name||
               read.i32(a+L.nodeIndex)!==index||read.utf16(name+L.stringData,size)!==value)continue;
            rows.push({name:value,index,address:hex(a),klass:label});
          }catch(_){}
        }
      }
    }
  }
  return {rows,classes:[...classes.values()],attempted,failed};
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
  const read=fridaReadAdapter(),candidates=[],seen=new Set(),coverage=[],rejections={};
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
          }catch(e){rejected++; const reason=String(e).replace(/ at \\d+$/,''); rejections[reason]=(rejections[reason]||0)+1;}
        }
      }catch(_){failed++;}
      if(hitLimit||exact)break;
    }
    coverage.push({base:r.base,size:r.size,scanned:done});
  }
  let anchorEvidence=null,anchored=null,correctedAttempts=0;
  const sublists=[],extraAnchors=[];
  if(!exact && anchorHits>0){
    anchorEvidence=inspectNamedAnchor(ranges,anchor);
    if(anchorEvidence.typed_nodes.length || anchorEvidence.reference_classes.some(n=>n.klass==="PJJOHIPIIKI" && n.name_offset==="0x48")){
      anchored=anchoredListCandidates(ranges,anchorEvidence,expected);
      sublists.push(...anchored.partialLists);
      if(anchored.matches.length){candidates.push(...anchored.matches);exact=true;}
    }
    // If the original typed node proves a different name field, retry only
    // addresses already observed with List.size == 69, without rescanning.
    for(const offset of exact?[]:anchorEvidence.typed_name_offsets){
      if(BigInt(offset)===FITTING_LAYOUT.nodeName)continue;
      for(const list of seen){
        correctedAttempts++;
        try{
          const row=readFittingListCandidate(read,list,BigInt(offset));
          const observed=new Set(row.rows.map(n=>n.name));
          if(names.size===69&&observed.size===69&&[...observed].every(n=>names.has(n))){
            candidates.push({...row,observed_name_offset:hexOffset(offset)});
            exact=true;break;
          }
        }catch(_){}
      }
      if(exact)break;
    }
  }
  const uniqueSublists=[...new Map(sublists.map(s=>[s.list,s])).values()];
  const covered=new Set(uniqueSublists.flatMap(s=>s.rows.map(r=>r.name)));
  const missingNodes=exact?null:findMissingTypedNodes(ranges,uniqueSublists,anchorEvidence,expected);
  function hexOffset(n){return "0x"+n.toString(16);}
  const eligible=ranges.reduce((n,r)=>n+r.size,0);
  return {kind:"bounded_list_discovery",mode,pagemap_error:pagemapError,
    scanned_bytes:scanned,eligible_bytes:eligible,
    original_virtual_bytes:source.reduce((n,r)=>n+r.size,0),
    resident_bytes:source.reduce((n,r)=>n+r.rss,0),
    anchor_name:anchor,anchor_hits:anchorHits,exact_match_early_stop:exact,
    anchor_evidence:anchorEvidence,anchored_lookup:anchored&&{...anchored,matches:anchored.matches.length},corrected_attempts:correctedAttempts,rejection_reasons:rejections,
    failed_chunks:failed,hit_limit:hitLimit,attempted,rejected,
    truncated:mode!=="present_pages"||scanned<eligible||hitLimit||failed>0,
    coverage,candidates,sublists:uniqueSublists,sublist_name_count:covered.size,extra_anchors:extraAnchors,missing_nodes:missingNodes};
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
  module.exports = {readFittingCandidate, readFittingListCandidate, discoverListCandidates, prioritizeResidentRanges, presentPageRuns, boundedAsciiName, FITTING_LAYOUT};
if (typeof rpc !== "undefined")
  rpc.exports = {readcandidate: owner => readFittingCandidate(fridaReadAdapter(), BigInt(owner)), discover: scanFittingLists};
