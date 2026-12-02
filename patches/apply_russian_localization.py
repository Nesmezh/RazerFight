#!/usr/bin/env python3
"""Use the original Russian APK dictionary. Supplemental UI translations are separate."""
import collections,json,hashlib,os,re
import xml.etree.ElementTree as ET
from pathlib import Path
R=Path(os.environ.get("PROJECT_DIR",".")).resolve()
A=R/"assets"
def write(p,v):(R/p).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding="utf-8")
def load(lang):
 p=R/"source_data/config/localizations"/(lang+".xml")
 root=ET.parse(p)
 return {e.get("Title"):"".join(e.itertext()).strip() for e in root.iter("Word") if e.get("Title")},hashlib.sha256(p.read_bytes()).hexdigest()
rus,ru_sha=load("rus");eng,en_sha=load("eng")
assert len(rus)>3000 and rus["menu"]=="МЕНЮ" and rus["startFight"]=="В БОЙ!"
def resolve(db,key):
 seen=set()
 while key in db and key not in seen:
  seen.add(key);v=db[key]
  if v.startswith("%") and v[1:] in db:key=v[1:];continue
  return v
 return ""
# Exact aliases and unambiguous English-to-Russian mappings from the same
# localization keys; never infer a translation from a similarly named item.
values=collections.defaultdict(set)
for key in sorted(eng.keys()&rus.keys()):
 en=resolve(eng,key);ru=resolve(rus,key)
 if en and ru and en!=ru:values[en].add(ru)
original={en:next(iter(v)) for en,v in values.items() if len(v)==1}
original.update({key:resolve(rus,key) for key in rus if resolve(rus,key) and key!=resolve(rus,key)})
supplement={"DOJO":"ДОДЗЁ","MAP":"КАРТА","SHOP":"МАГАЗИН","PROFILE":"ПРОФИЛЬ","SETTINGS":"НАСТРОЙКИ","MENU":"МЕНЮ","MOD TOOLS":"ИНСТРУМЕНТЫ МОДА","ARENAS":"АРЕНЫ","MAGIC LAB":"ЛАБОРАТОРИЯ МАГИИ","EDITOR":"РЕДАКТОР","ACHIEVEMENTS":"ДОСТИЖЕНИЯ","PERKS":"СПОСОБНОСТИ","RESULTS":"РЕЗУЛЬТАТЫ","FORGE":"КУЗНИЦА","INVENTORY":"ИНВЕНТАРЬ","PAUSE":"ПАУЗА","DRAW":"НИЧЬЯ","READY":"ГОТОВЬСЯ","SHADOW":"ТЕНЬ","RIVAL":"ПРОТИВНИК","FIGHT":"В БОЙ!","Fight!":"В БОЙ!","FIGHT!":"В БОЙ!","YOU WIN":"ПОБЕДА","YOU LOSE":"ПОРАЖЕНИЕ","ROUND":"РАУНД","TIME'S UP":"ВРЕМЯ ВЫШЛО","PERFECT":"ИДЕАЛЬНО","HARD":"ЖЁСТКО","BRUTAL":"ЖЕСТОКО","AGGRESSIVE":"АГРЕССИВНО","CRAZY":"БЕЗУМНО","FANTASTIC":"ФАНТАСТИЧЕСКИ","All":"Все","Other":"Другое","Weapon":"Оружие","Armor":"Броня","Helm":"Шлем","Helmet":"Шлем","Ranged":"Метательное оружие","Magic":"Магия","Damage":"Урон","Unarmed":"Без оружия","Defense":"Защита","Level":"Уровень","Back":"Назад","Next >":"Далее >","< Prev":"< Назад","Continue":"Продолжить","Resume":"Продолжить бой","Exit fight":"Выйти из боя","Finish":"Завершить","Next round":"Следующий раунд","Arena select":"Выбор арены","Magic Lab":"Лаборатория магии","Forge":"Кузница","Perks":"Способности","Achievements":"Достижения","Mod editor":"Редактор мода","Mod tools":"Инструменты мода","Test":"Проверить","Fights":"Бои","WORLD MAP":"КАРТА МИРА","Mod stages":"Бои мода","Raids / RF2 bosses":"Рейды и боссы RF2","Map artwork":"Карта","PRACTICE ARENAS / ORIGINAL BACKGROUNDS":"ТРЕНИРОВОЧНЫЕ АРЕНЫ","MAGIC LAB / ORIGINAL DEFINITIONS":"ЛАБОРАТОРИЯ МАГИИ","Local test with full charge; saved equipment is unchanged.":"Тест с полным зарядом. Сохранённая экипировка не меняется.","FORGE / FREE LOCAL TESTING (not original prices)":"КУЗНИЦА / ЛОКАЛЬНЫЙ ТЕСТ","MOD EDITOR / LOCAL STAT OVERRIDES":"РЕДАКТОР ХАРАКТЕРИСТИК","EQUIPPED":"НАДЕТО","OWNED":"КУПЛЕНО","Model unavailable":"Модель недоступна","Partial model":"Модель перенесена частично","Original geometry*":"Оригинальная геометрия*","Equip":"Надеть","Upgrade":"Улучшить","Reset":"Сбросить","Claimed":"Получено","Claim":"Получить","Saved":"Сохранено","Requires owned item":"Необходимо приобрести предмет","No supported enchantment in original recipe":"В оригинальном рецепте нет поддерживаемого зачарования","Recipe has no supported effect":"В рецепте нет поддерживаемого эффекта","Changes stored locally; only supported damage/defense stat affects the fight.":"Изменения сохраняются локально. На бой влияют поддерживаемые параметры урона и защиты.","Free local testing: cycle original slot-compatible ordinary effects. Set abilities use reconstructed local handlers; original scripts are not executed.":"Локальная проверка оригинальных зачарований. Способности комплектов используют восстановленные обработчики.","ORIGINAL DIALOG ARCHIVE / NOT CAMPAIGN PROGRESSION":"АРХИВ ОРИГИНАЛЬНЫХ ДИАЛОГОВ","PERK CATALOG (source definitions; full trigger VM not implemented)":"КАТАЛОГ СПОСОБНОСТЕЙ","ACHIEVEMENTS / LOCAL COUNTERS":"ДОСТИЖЕНИЯ","STORY / EXACT MATCHED ORIGINAL DIALOG":"ОРИГИНАЛЬНЫЙ ДИАЛОГ","[WIN]":"[ПОБЕДА]","ON":"ВКЛ.","OFF":"ВЫКЛ.","On":"Вкл.","Off":"Выкл.","Normal":"Обычное","High":"Высокое","Reset 100%":"Сбросить до 100%","FPS · Physics 60 Hz":"Кадры/с · Физика 60 Гц","FPS · Physics 120 Hz":"Кадры/с · Физика 120 Гц","No items in this category":"В этой категории нет предметов","Try item":"Опробовать","Mythical recipes":"Мифические рецепты","Mythical enchantments":"Мифические зачарования","Original model unavailable":"Оригинальная модель недоступна","Simple":"Простое","Medium":"Среднее","LOCKED":"ЗАКРЫТО","Not for sale":"Не продаётся","Select an item":"Выбери предмет","Already owned":"Предмет уже куплен","Locked / hidden":"Предмет закрыт или скрыт","Not enough coins":"Недостаточно монет","Not enough gems":"Недостаточно самоцветов","No explicit shop price":"Цена предмета не указана","Not owned":"Предмет не куплен","Not an equipment slot":"Недопустимый слот экипировки","No available upgrade":"Нет доступного улучшения","Not enough currency or no price":"Недостаточно валюты или цена не указана","Unnamed achievement":"Достижение без названия","Already claimed":"Награда уже получена","Counter not reached":"Условие ещё не выполнено","No original price for recipe":"В оригинале не указана стоимость рецепта","Unavailable":"Недоступно","unavailable":"недоступно","Not enough forge materials":"Недостаточно ресурсов для зачарования","Unknown mythic effect":"Неизвестный мифический эффект","Unknown group":"Неизвестная группа","Already applied":"Уже применено","Not an ordinary recipe":"Это не обычный рецепт","No supported recipe variation":"Нет поддерживаемого варианта рецепта","Round won":"Раунд выигран","Round lost":"Раунд проигран","Match won":"Бой выигран","Match lost":"Бой проигран","Draw":"Ничья","Win":"Победа","Loss":"Поражение","Training":"Тренировка","Survival":"Выживание","Tournament":"Турнир","Challenge":"Испытание","Original definition":"Оригинальный бой","Save failed":"Не удалось сохранить","PerfectRound":"Идеальный раунд","5 matching slots activate a set":"Для активации комплекта нужны 5 предметов","Roll":"Кувырок","Grab":"Захват","CONTROLS":"УПРАВЛЕНИЕ","Controls":"Управление","Graphics":"Графика","GRAPHICS":"ГРАФИКА","SAVE":"СОХРАНИТЬ","Cancel":"Отмена","OK":"ОК","Loading":"Загрузка","Yes":"Да","No":"Нет","WeaponDamage":"Урон оружием","UnarmedDamage":"Урон без оружия","BodyDefense":"Защита тела","HeadDefense":"Защита головы","RangedDamage":"Урон метательным оружием","MagicDamage":"Урон магией","Energy":"Энергия","Difficulty":"Сложность","Saves":"Сохранения","RAZERFIGHT":"RazerFight","RAZERFIGHT 2":"RazerFight 2"}
# Original labels take precedence for explicit source aliases.
for en,key in {"DOJO":"Dojo_Title","MAP":"Map_Title","SHOP":"Shop_Title","PROFILE":"Profile_Title","SETTINGS":"Settings_Title","MENU":"menu","FIGHT!":"startFight","FIGHT":"dlgStoryBtnFight","SHADOW":"NAME_SHADOW","Back":"Back_hint","Buy":"Buy_hint","Upgrade":"Upgrade_hint","EQUIP":"btnShopEquip","CONTINUE":"dlgStoryBtnContinue"}.items():
 if key in rus:supplement[en]=resolve(rus,key)
# Keep all data keys and original English dictionary intact for provenance.
p=A/"data/content.json";d=json.loads(p.read_text(encoding="utf-8"))
d["profile"]["attrs"]["Language"]="rus"
d["localization"]["rus"]=rus
p.write_text(json.dumps(d,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
write("assets/data/russian_display.json",{"original":original,"supplement":supplement})
def patch(path,old,new):
 p=R/path;s=p.read_text(encoding="utf-8")
 assert s.count(old)==1,(path,old,s.count(old))
 p.write_text(s.replace(old,new,1),encoding="utf-8")
# Resolve item, boss, perk, dialogue, location, achievement and UI keys in Russian.
patch("src/content.rs",'pub fn tr(&self,id:&str)->String{self.localization.get("eng").and_then(|m|m.get(id)).cloned().unwrap_or_else(||id.to_string())}','pub fn tr(&self,id:&str)->String{let mut key=id;let mut seen=std::collections::BTreeSet::new();if let Some(db)=self.localization.get("rus"){while seen.insert(key){let Some(v)=db.get(key)else{break};if let Some(next)=v.strip_prefix("%").filter(|n|db.contains_key(*n)){key=next;continue;}if !v.is_empty(){return v.clone();}break;}}crate::localization::display(id)}')
patch("src/lib.rs","mod fonts;","mod fonts;\nmod localization;")
patch("src/lib.rs","ui::mythic_status,audio::sync,audio::effects).chain()","ui::mythic_status,audio::sync,audio::effects,localization::translate).chain()")
# A source-bound map already uses the original Russian aliases. Route through
# Content::tr for consistent recursive alias resolution.
p=R/"src/original_map.rs";s=p.read_text(encoding="utf-8")
s,n=re.subn(r'fn tr\(c:&Content,key:&str\)->String\{[^\n]+\}',"fn tr(c:&Content,key:&str)->String{c.tr(key)}",s)
assert n==1; p.write_text(s,encoding="utf-8")
# Fix mixed-language fragments without changing the state machine.
p=R/"src/menu_equipment.rs";s=p.read_text(encoding="utf-8")
s=s.replace('format!("{name} — unavailable")','format!("{name} — недоступно")')
s=s.replace('format!("Materials: {} / {} / {} · 5 matching slots activate a set"','format!("Ресурсы: {} / {} / {} · Для активации комплекта нужны 5 предметов"')
p.write_text(s,encoding="utf-8")
p=R/"src/menu.rs";s=p.read_text(encoding="utf-8")
s=s.replace('format!("Buy {}c / {}g"','format!("Купить: {} монет / {} самоцветов"')
s=s.replace('format!("{} | {} | Lv {} | {}"','format!("{} | {} | Ур. {} | {}"')
# Technical arena and perk keys should not be printed next to translated names.
s=s.replace('button(&mut cmd,root,id,Act::PracticeArena(i))','button(&mut cmd,root,c.tr(id),Act::PracticeArena(i))')
s=s.replace('format!("{} | {}",x.id,c.tr(&x.id))','c.tr(&x.id)')
p.write_text(s,encoding="utf-8")
(R/"src/localization.rs").write_text("//! Presentation-only Russian localization. Never translate game IDs or save values.\nuse bevy::prelude::*;\nuse std::{collections::BTreeMap,sync::OnceLock};\nuse serde::Deserialize;\n#[derive(Deserialize)]struct Dictionary{original:BTreeMap<String,String>,supplement:BTreeMap<String,String>}\nfn dictionary()->&'static Dictionary{static D:OnceLock<Dictionary>=OnceLock::new();D.get_or_init(||serde_json::from_str(include_str!(\"../assets/data/russian_display.json\")).expect(\"Russian source dictionary\"))}\nfn exact(s:&str)->Option<&'static str>{let d=dictionary();d.supplement.get(s).or_else(||d.original.get(s)).map(String::as_str)}\npub fn display(s:&str)->String{\n if s.is_empty(){return String::new();}\n if let Some(v)=exact(s){return v.to_owned();}\n // Composite labels are constructed by the Rust UI; translate each field\n // without changing numeric values, identifiers or save state.\n for sep in [\" | \",\" · \",\" — \",\"\\n\"]{\n  if s.contains(sep){return s.split(sep).map(display).collect::<Vec<_>>().join(sep);}\n }\n for (prefix,ru) in [(\"Page \",\"Страница \"),(\"Lv \",\"Ур. \"),(\"Buy \",\"Купить \"),(\"Upgrade \",\"Улучшить \"),(\"Active: \",\"Активно: \"),(\"Materials: \",\"Ресурсы: \"),(\"Music: \",\"Музыка: \"),(\"Sound: \",\"Звук: \"),(\"Bloom: \",\"Свечение: \"),(\"Motion Blur: \",\"Размытие в движении: \"),(\"Apply \",\"Применить \"),(\"Save failed: \",\"Ошибка сохранения: \"),(\"Round \",\"Раунд \"),(\"FPS: \",\"Кадры/с: \")]{\n  if let Some(t)=s.strip_prefix(prefix){return format!(\"{ru}{}\",display(t));}\n }\n for (suffix,ru) in [(\" coins\",\" монет\"),(\" gems\",\" самоцветов\"),(\" FPS\",\" кадр/с\"),(\" COMBO\",\" КОМБО\"),(\" Hz\",\" Гц\")]{\n  if let Some(t)=s.strip_suffix(suffix){return format!(\"{}{ru}\",display(t));}\n }\n // Preserve names/brands and already-localized source text as-is.\n s.to_owned()\n}\npub fn translate(mut q:Query<&mut Text,Changed<Text>>){\n for mut t in &mut q{let v=display(&t.0);if v!=t.0{**t=v;}}\n}\n#[cfg(test)]mod tests{use super::*;#[test]fn russian_display_and_numbers(){assert_eq!(display(\"MENU\"),\"МЕНЮ\");assert_eq!(display(\"Buy 100 coins\"),\"Купить 100 монет\");assert_eq!(display(\"Music: ON\"),\"Музыка: ВКЛ.\");assert_eq!(display(\"3 COMBO\"),\"3 КОМБО\");assert_eq!(display(\"Page 2 / 8\"),\"Страница 2 / 8\");assert_eq!(display(\"Тень\"),\"Тень\");assert_eq!(display(\"RazerFight 2\"),\"RazerFight 2\");assert_eq!(display(\"WPN_ITU_IPRAXHIM_MADE\"),\"Катана Иту\");let unknown=\"RF_TEST_UNKNOWN_LOCALIZATION_KEY_9f7c\";assert!(exact(unknown).is_none());assert_eq!(display(unknown),unknown);assert!(dictionary().original.len()>1000);}}\n",encoding="utf-8")
# Audit coverage rather than pretending untranslated source keys are translated.
def covered(k):return bool(k and resolve(rus,k))
missing={}
for typ,entries in (("items",d["items"]),("fights",d["fights"]),("perks",d["perks"]),("locations",d["locations"])):
 keys={e.get("title") if typ=="fights" else e.get("id") for e in entries}
 missing[typ]=sorted(k for k in keys if k and not covered(k))
write("analysis/russian_localization_report.json",{"language":"rus","font":"AGOpusBold (original APK localization.xml)","russian_source_entries":len(rus),"russian_source_sha256":ru_sha,"english_source_sha256":en_sha,"exact_source_display_entries":len(original),"supplemental_ui_translations":len(supplement),"missing_source_aliases":missing,"ambiguous_english_source_values":sorted(k for k,v in values.items() if len(v)>1),"limitations":["Baked original text sprites remain original art; not replaced by synthetic graphics","Internal IDs and unknown source aliases are not guessed","Runtime Android review required; no assertion of pixel equivalence"]})
print("Russian localization:",len(rus),"original keys;",len(original),"source aliases/display translations;",len(supplement),"supplemental UI strings; missing source aliases:",{k:len(v) for k,v in missing.items()})
