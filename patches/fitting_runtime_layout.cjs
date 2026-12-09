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

function readFittingCandidate(read, owner) {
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
  owner = requirePointer(owner, "owner");
  const container = requirePointer(read.pointer(owner + L.ownerContainer), "container");
  const list = requirePointer(read.pointer(container + L.containerList), "list");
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
  if (read.pointer(owner + L.ownerContainer) !== container ||
      read.pointer(container + L.containerList) !== list ||
      read.pointer(list + L.listItems) !== items ||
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
  return {kind: "runtime_candidate", timing_verified: false, owner: "0x"+owner.toString(16),
    list: "0x"+list.toString(16), version, rows};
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
  module.exports = {readFittingCandidate, FITTING_LAYOUT};
if (typeof rpc !== "undefined")
  rpc.exports = {readcandidate: owner => readFittingCandidate(fridaReadAdapter(), BigInt(owner))};
