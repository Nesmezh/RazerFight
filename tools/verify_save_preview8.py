"""Static/data checks and a synthetic DEX packaging test. Not a Rust/Android runtime test."""
import hashlib,json,pathlib,struct,subprocess,sys,tempfile,zipfile,zlib
from add_save_bridge import check_dex
root=pathlib.Path(__file__).resolve().parents[1]
read=lambda name:(root/name).read_text()
p=read('src/profile.rs');a=read('src/save_archive.rs');m=read('src/save_menu.rs');j=read('android_bridge/com/razerfight/bridge/SaveBridge.java');b=read('.github/workflows/build.yml');lib=read('src/lib.rs');core=read('src/core.rs')
import re
fields=set(re.findall(r'pub (\w+):',p.split('impl Default')[0]))
expected={'total_round_wins','control_layout','forge_materials','forge_rng','money','gems','xp','level','owned','equipped','completed','counters','claimed','enchantments','enchantment_aspects','mythic_enchantments','overrides','music','sound','fps_limit','bloom_mode','motion_blur_percent','tutorial_done'}
assert fields==expected,(fields^expected)
assert 'serde_json::to_string(p)' in a and 'Sha256::digest' in a and '2*1024*1024' in a and '2L * 1024 * 1024' in j
assert a.index('atomic_write(backup,&snapshot)?;')<a.index('atomic_write(path,&next)?;')
assert 'create_new(true)' in a and 'f.sync_all()' in a and 'fs::rename(&tmp,path)' in a
assert 'pub fn save' not in read('src/save_system.rs') and 'profile.total_round_wins=Some(f.wins)' in core and 'profile.total_round_wins.unwrap_or_else(save_system::load)' in lib
assert 'menu_fidelity::settings_controls' in read('src/menu.rs') and 'Act::Go(Screen::SaveSettings)' in read('src/menu_fidelity.rs') and 'save_menu::handle,save_menu::poll' in lib
assert all('Action::'+v in m for v in ['Save','Checkpoint','Backup','Import','Export','Share','Confirm','Cancel','Back'])
assert 'archive::apply_at' in m and 'm.candidate.take()' in m and 'archive::decode' in m
assert all(v in j for v in ['ACTION_OPEN_DOCUMENT','ACTION_CREATE_DOCUMENT','ACTION_SEND','FLAG_GRANT_READ_URI_PERMISSION','ClipData.newRawUri','new Thread','total>LIMIT','result.tmp'])
assert 'bevy::window::ANDROID_APP' in read('src/save_bridge.rs') and 'app.activity_as_ptr()' in read('src/save_bridge.rs')
assert 'has_code = true' in read('Cargo.toml') and 'd8" --min-api 24' in b and 'add_save_bridge.py' in b and b.index('add_save_bridge.py')<b.index('"$BT/zipalign" -P 16 -f')<b.index('"$BT/apksigner" sign')
assert 'verify_save_preview8.py' in b and 'cargo test --lib' in b and 'android.permission.INTERNET' in b
c=json.loads(read('assets/data/content.json'));ids={x['id']:x for x in c['items']};base=c['profile'];assert all(id in ids for id in base['owned']);assert all(id in base['owned'] and ids[id]['kind']==slot for slot,id in base['equipped'].items());assert int(base['attrs']['Money'])>2**31;assert sum(x<0 for x in base['owned'].values())==2
# Synthetic minimal DEX header + tables only to exercise class whitelist and APK repacker.
# This is not compiled Java and is never shipped as game code.
def fixture(cls):
    s=cls.encode();payload=bytes([len(s)])+s+b'\0';n=152+len(payload);d=bytearray(n);d[:8]=b'dex\n035\0';
    for off,val in [(32,n),(36,112),(40,0x12345678),(56,1),(60,112),(64,1),(68,116),(96,1),(100,120),(104,len(payload)),(108,152),(112,152),(116,0),(120,0)]:struct.pack_into('<I',d,off,val)
    d[152:]=payload;d[12:32]=hashlib.sha1(d[32:]).digest();struct.pack_into('<I',d,8,zlib.adler32(d[12:])&0xffffffff);return bytes(d)
valid=fixture('Lcom/razerfight/bridge/SaveBridge;');assert check_dex(valid)==['Lcom/razerfight/bridge/SaveBridge;']
for bad in [fixture('Lcom/unexpected/Code;'),valid[:-1],valid[:-1]+b'X']:
    try:check_dex(bad)
    except (AssertionError,ValueError,struct.error,IndexError):pass
    else:raise AssertionError('Invalid DEX accepted')
with tempfile.TemporaryDirectory() as td:
    d=pathlib.Path(td);apk=d/'base.apk';out=d/'out.apk';dex=d/'classes.dex';dex.write_bytes(valid)
    with zipfile.ZipFile(apk,'w') as z:z.writestr('lib/arm64-v8a/librazerfight.so',b'native');z.writestr('assets/example.json',b'{}');z.writestr('META-INF/OLD.SF',b'old');z.writestr('AndroidManifest.xml',b'synthetic')
    subprocess.run([sys.executable,str(root/'tools/add_save_bridge.py'),str(apk),str(dex),str(out)],check=True,capture_output=True)
    with zipfile.ZipFile(out) as z:assert z.testzip() is None and z.read('classes.dex')==valid and z.read('assets/example.json')==b'{}' and 'META-INF/OLD.SF' not in z.namelist()
print(f'Save Preview 8 static checks: {len(fields)} profile fields, {len(base["owned"])} initial owned items, {len(base["equipped"])} slots; legacy migration, UI/SAF wiring, synthetic DEX whitelist and APK repacker passed. No Rust/Android execution.')
