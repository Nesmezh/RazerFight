import json,zipfile,struct,sys,hashlib
from pathlib import Path
from probe import unpack
from serial import objects
from import_apk import named
from import_ui import texture
R=Path(__file__).resolve().parents[1]; A=R/'assets/magic'; A.mkdir(exist_ok=True)
M=dict(zip('FireBall EnergyBall IceBall LightningArrow MagicBomb FireSplash FirePillar MagicWave MagicDarkWave MagicWindWave MassBomb MagicAcidCloud MagicFireAura MagicColdAura RootStun MindThrow Snowball Windball WaterBall TigerBall SunBall MagicDragon MagicDeathRay MagicCyberDragonRay SpiritPillar MagicAsteroid IcePins Earthquake RatWave WaterWave Mushroom MagicSnowCloud MagicHeliosRay MagicScythe MagicKick'.split(), 'mgc_magic_fireball_middle mgc_magic_energy_ball_middle mgc_magic_ice_ball_middle mgc_magic_lightning_arrow_middle mgc_magic_bomb_middle mgc_magic_fire_splash_middle mgc_magic_fire_pillar_start mgc_magic_wave_middle mgc_magic_dark_wave_middle mgc_magic_wind_wave_middle mgc_magic_mass_bomb_middle mgc_magic_acid_cloud mgc_effect_fire_aura mgc_effect_cold_aura mgc_magic_root_stun_middle_1 mgc_magic_mind_throw_middle magic_snowball_middle magic_windball_middle mgc_magic_water_ball_middle mgc_magic_tiger_ball_middle mgc_magic_sun_loop mgc_magic_dragon mgc_magic_death_ray mgc_magic_cyber_dragon_ray mgc_magic_spirit_pillar_start mgc_magic_asteroid_middle mgc_magic_ice_pins_middle_1 mgc_magic_earth_quake_end mgc_rat_wave_middle mgc_water_wave_loop mgc_mushroom_loop_static mgc_magic_snow_cloud mgc_Helios_magic_beam mgc_magic_nrtyu_scythe mgc_magic_arcane_martial_art'.split()))
M.update(ArcaneBall='mgc_arcane_ball',Cards='mgc_hw24_cards_tower_vfx',EnergyPillar='mgc_effect_energy_pillar_start',FearRay='mgc_ray_loop',FlowerRootStun='mgc_magic_flower_stun_middle_1_vfx',GroundPunch='mgc_effect_hitting_the_ground_loop',HungerClaws='mgc_perk_hunger_claws_start',MagicHungerClaws='mgc_perk_hunger_claws_start',MagicRevenantAura='mgc_death_aura_idle',MagicSaw='mgc_effect_round_knife_big',MagicVolcano='mgc_volcano_magma_loop_vfx',MindThrowNormal='mgc_magic_mind_throw_middle',Sphere1='mgc_magic_small_sphere_middle',Sphere2='mgc_magic_mid_sphere_middle',Sphere3='mgc_magic_big_sphere_start',VodooMagic='magic_vodoo_middle',WarWhirl='mgc_war_ability_middle',WaterBallTide='mgc_magic_songofthetide_idle',Bomb='mgc_effect_bomb',Lightning='mgc_effect_lightning_end',LagoonBall='magic_lagoon_ball_middle',PinkWave='magic_wave_pink_middle')
M.update(PinkBall='mgc_effect_fireball_Kanade_loop',MassBombSeedOfCreation='mgc_cosmic_bomb',MagicThorns='mgc_forest_magic_loop_vfx',FuturistChestRayMagic='mgc_ray_loop',HermitStorm='mgc_effect_lightning_end',SporeOfDecay='effect_heal_loop',Projectile='mgc_saturn_projectile',TenebrisMagic='mgc_magic_mid_sphere_middle',BossPowerField='effect_electricity',BossLightningChain='mgc_effect_lightning_end',BossGrasp='mgc_effect_black_hand')
cat=json.loads((R/'analysis/bundle_catalog.json').read_text());available={t for b in cat for t in b.get('textures',[])}; wanted={v+'_low' if v+'_low' in available else v for v in M.values()};report={};errors=[]
def extract(z):
 global report,errors
 report={};errors=[]
 for b in cat:
  names=(set(b.get('textures',[]))&wanted)-report.keys()
  if not names:continue
  try:
   parts=unpack(z.read(b['name']));res={k.decode():v for k,v in parts if k.endswith(b'.resS')}
   for cab,raw in parts:
    if cab.endswith((b'.resS',b'.resource')):continue
    for path,cl,d in objects(raw):
     if cl!=28:continue
     n,p=named(d)
     if n not in names or n in report:continue
     try:
      im,fmt=texture(d,res);w,h=im.size;im.thumbnail((1024,1024));atlas=A/(n+'.png');im.save(atlas)
      side=min(im.size);tile=im.crop((0,0,side,side));box=tile.getbbox()
      if box:tile=tile.crop(box)
      tile.thumbnail((256,256));dest=A/(n+'_preview.png');tile.save(dest)
      report[n]={'source':b['name'],'path_id':path,'size':[w,h],'file':str(dest.relative_to(R/'assets')),'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'atlas_sha256':hashlib.sha256(atlas.read_bytes()).hexdigest()}
     except Exception as e:errors.append([n,str(e)])
  except Exception as e:errors.append([b['name'],str(e)])
 fx={k:report.get(v+'_low',report.get(v,{})).get('file') for k,v in M.items()};fx={k:v for k,v in fx.items() if v};(R/'assets/data/magic_fx.json').write_text(json.dumps(fx));(R/'analysis/magic_fx_report.json').write_text(json.dumps({'textures':report,'errors':errors,'mapped':fx},indent=2));print('FX',len(report),'mapped',len(fx),'errors',errors)

if __name__=="__main__":
 with zipfile.ZipFile(sys.argv[1]) as z:extract(z)
