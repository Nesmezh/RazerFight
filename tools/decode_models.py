#!/usr/bin/env python3
"""Recover AES-CBC parameters from this APK's IL2CPP v31 metadata without running it."""
import base64,struct,xml.etree.ElementTree as ET
from cryptography.hazmat.primitives.ciphers import Cipher,algorithms,modes
from cryptography.hazmat.primitives.padding import PKCS7

def parameters(metadata):
    if metadata[:8]!=b'\xaf\x1b\xb1\xfa\x1f\0\0\0': raise ValueError('unsupported metadata version')
    off,size=struct.unpack_from('<II',metadata,0x40)
    data_off,data_size=struct.unpack_from('<II',metadata,0x48)
    if off+size>len(metadata) or data_off+data_size>len(metadata):raise ValueError('truncated metadata')
    fields={i:d for i,t,d in struct.iter_unpack('<III',metadata[off:off+size])}
    def field(i):
        d=fields[i]
        if d+64>data_size:raise ValueError('bad field offset')
        return metadata[data_off+d:data_off+d+64]
    def decode_pair(a,b):
        x=bytes(i^j for i,j in zip(field(a),field(b)))
        string,sep,_=x.partition(b'\xee\x91\x8f')
        if not sep:raise ValueError('missing IL2CPP string terminator')
        return base64.b64decode(string,validate=True)
    key=decode_pair(18650,18651);iv=decode_pair(18654,18655)
    if len(key)!=32 or len(iv)!=16:raise ValueError('unexpected key/IV lengths')
    return key,iv

def decode(payload,params):
    key,iv=params
    raw=base64.b64decode(b''.join(payload.split()),validate=True)
    if not raw or len(raw)%16:raise ValueError('not AES block data')
    decryptor=Cipher(algorithms.AES(key),modes.CBC(iv)).decryptor()
    padded=decryptor.update(raw)+decryptor.finalize()
    unpad=PKCS7(128).unpadder();out=unpad.update(padded)+unpad.finalize()
    root=ET.fromstring(out)
    if root.tag!='Scene' or (root.find('Nodes') is None and root.find('Figures') is None):raise ValueError('not a model Scene')
    # Independent byte-for-byte ciphertext round trip.
    pad=PKCS7(128).padder();padded2=pad.update(out)+pad.finalize()
    enc=Cipher(algorithms.AES(key),modes.CBC(iv)).encryptor()
    if enc.update(padded2)+enc.finalize()!=raw:raise ValueError("ciphertext round-trip mismatch")
    return out

def from_apk(z):
    entries=[n for n in z.namelist() if n.endswith('/global-metadata.dat')]
    if len(entries)!=1:raise ValueError(f'expected one metadata file, found {len(entries)}')
    return parameters(z.read(entries[0]))
