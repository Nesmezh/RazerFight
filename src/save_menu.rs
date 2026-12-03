//! Offline save UI. Import always stages and validates, then waits for explicit confirmation.
use bevy::prelude::*;
use crate::{campaign::{Screen,Session},content::Content,core::Fight,input::Controls,profile::Profile,save_archive as archive};
use std::{fs,path::PathBuf};
#[derive(Clone,Copy,Component)]pub(crate) enum Action{Save,Checkpoint,Backup,Import,Export,Share,Confirm,Cancel,Back}
#[derive(Clone,Copy,PartialEq,Eq)]enum Operation{Import,Export,Share}
impl Operation{#[cfg(target_os="android")]fn name(self)->&'static str{match self{Self::Import=>"import",Self::Export=>"export",Self::Share=>"share"}}}
struct Pending{op:Operation,dir:PathBuf}
#[derive(Resource,Default)]pub struct Manager{pending:Option<Pending>,candidate:Option<archive::Candidate>,status:String}
fn label(c:&mut Commands,p:Entity,text:impl Into<String>,size:f32){let e=c.spawn((Text::new(text),TextFont{font_size:size,..default()},TextColor(Color::srgb(0.20,0.12,0.07)))).id();c.entity(p).add_child(e);}
fn row(c:&mut Commands,p:Entity)->Entity{let e=c.spawn(Node{flex_direction:FlexDirection::Row,flex_wrap:FlexWrap::Wrap,column_gap:Val::Px(8.),row_gap:Val::Px(4.),justify_content:JustifyContent::Center,..default()}).id();c.entity(p).add_child(e);e}
fn button(c:&mut Commands,p:Entity,server:&AssetServer,text:&str,act:Action){let e=c.spawn((Button,act,Node{padding:UiRect::axes(Val::Px(12.),Val::Px(5.)),min_height:Val::Px(32.),align_items:AlignItems::Center,justify_content:JustifyContent::Center,..default()},crate::menu_source::skin(server,if matches!(act,Action::Confirm|Action::Save){"CommonButtons.BtnGreen"}else{"CommonButtons.BtnDark"}))).id();c.entity(p).add_child(e);let t=c.spawn((Text::new(text),TextFont{font_size:15.,..default()},TextColor(Color::srgb(0.97,0.91,0.80)))).id();c.entity(e).add_child(t);}
pub fn draw(cmd:&mut Commands,server:&AssetServer,p:&Profile,m:&Manager){
    let root=cmd.spawn((crate::menu::MenuRoot,Node{position_type:PositionType::Absolute,width:Val::Percent(100.),height:Val::Percent(100.),..default()},ImageNode{color:Color::srgb(0.82,0.74,0.62),..ImageNode::new(server.load("fight/dojo_bg.png"))},GlobalZIndex(20))).id();
    let panel=cmd.spawn((Node{position_type:PositionType::Absolute,left:Val::Percent(14.),top:Val::Percent(7.),width:Val::Percent(72.),height:Val::Percent(86.),padding:UiRect::all(Val::Px(14.)),flex_direction:FlexDirection::Column,row_gap:Val::Px(6.),align_items:AlignItems::Center,justify_content:JustifyContent::Center,overflow:Overflow::clip(),..default()},crate::menu_source::skin(server,"DialogScroll.Background_Center"))).id();cmd.entity(root).add_child(panel);
    label(cmd,panel,"СОХРАНЕНИЯ",25.);
    if let Some(q)=&m.candidate{
        label(cmd,panel,format!("Импорт: {}",q.version),16.);
        label(cmd,panel,format!("Уровень {}  |  Монеты {}  |  Самоцветы {}",q.profile.level,q.profile.money,q.profile.gems),15.);
        label(cmd,panel,format!("Предметы: {}  |  Победы: {}  |  FPS: {}",q.profile.owned.len(),q.profile.total_round_wins.unwrap_or(0),q.profile.fps_limit),15.);
        if q.legacy{label(cmd,panel,"Старый профиль: недостающие настройки восстановлены по умолчанию.",13.);}
        label(cmd,panel,"Текущий прогресс будет заменён. Резервная копия создаётся автоматически.",14.);
        let r=row(cmd,panel);button(cmd,r,server,"Заменить сохранение",Action::Confirm);button(cmd,r,server,"Отмена",Action::Cancel);
    }else if m.pending.is_some(){label(cmd,panel,"Ожидание системного выбора файла…",17.);label(cmd,panel,"После возврата результат появится здесь.",14.);button(cmd,panel,server,"Прекратить ожидание",Action::Cancel);}
    else{
        label(cmd,panel,format!("Уровень {}  |  Предметы: {}  |  Победы: {}",p.level,p.owned.len(),p.total_round_wins.unwrap_or(0)),16.);
        let r=row(cmd,panel);button(cmd,r,server,"Сохранить сейчас",Action::Save);button(cmd,r,server,"Импорт",Action::Import);button(cmd,r,server,"Экспорт",Action::Export);button(cmd,r,server,"Поделиться",Action::Share);
        let r=row(cmd,panel);if archive::checkpoint().is_file(){button(cmd,r,server,"Загрузить ручную копию",Action::Checkpoint);}if archive::backup().is_file(){button(cmd,r,server,"Вернуть прошлое сохранение",Action::Backup);}
        label(cmd,panel,if cfg!(target_os="android"){"Файл .rfsave. При отправке сначала выбери, куда сохранить файл."}else{"Импорт с saves/import.rfsave; экспорт в saves/export.rfsave."},13.);
        button(cmd,panel,server,"Назад",Action::Back);
    }
    if !m.status.is_empty(){label(cmd,panel,&m.status,13.);}
}
fn stage(m:&mut Manager,path:&std::path::Path,c:&Content)->Result<(),String>{m.candidate=Some(archive::decode(&archive::read_limited(path)?,c)?);Ok(())}
#[cfg(target_os="android")]
fn transfer(m:&mut Manager,op:Operation,p:&Profile,c:&Content)->Result<(),String>{
    let token=archive::token();let dir=crate::save_bridge::files_dir()?.join("save-transfer").join(&token);
    fs::create_dir_all(&dir).map_err(|e|e.to_string())?;
    let r=(||{if op!=Operation::Import{archive::atomic_write(&dir.join("output.rfsave"),&archive::encode(p,c)?)?;}crate::save_bridge::launch(&token,op.name())})();
    if r.is_err(){let _=fs::remove_dir_all(&dir);return r;}
    m.pending=Some(Pending{op,dir});Ok(())
}
#[cfg(not(target_os="android"))]
fn transfer(m:&mut Manager,op:Operation,p:&Profile,c:&Content)->Result<(),String>{
    if op==Operation::Import{stage(m,&archive::desktop_import(),c)}else{archive::atomic_write(&archive::desktop_export(),&archive::encode(p,c)?)?;m.status="Файл saves/export.rfsave готов к отправке.".into();Ok(())}
}
pub fn handle(mut s:ResMut<Session>,mut p:ResMut<Profile>,mut f:ResMut<Fight>,mut controls:ResMut<Controls>,mut m:ResMut<Manager>,c:Res<Content>,mut tr:ResMut<crate::menu_transition::Transition>,keys:Res<ButtonInput<KeyCode>>,q:Query<(&Interaction,&Action),(Changed<Interaction>,With<Button>)>){
    if s.screen!=Screen::SaveSettings||tr.blocks(s.screen){return;}
    let pressed=q.iter().find_map(|(i,a)|(*i==Interaction::Pressed).then_some(*a));
    let action=if keys.just_pressed(KeyCode::Escape)||controls.exit{controls.exit=false;Some(if m.pending.is_some()||m.candidate.is_some(){Action::Cancel}else{Action::Back})}else{pressed};let Some(a)=action else{return;};
    if m.pending.is_some()&&!matches!(a,Action::Cancel){return;}if m.candidate.is_some()&&!matches!(a,Action::Cancel|Action::Confirm){return;}
    m.status.clear();
    let r:Result<(),String>=(||{match a{
        Action::Back=>{tr.request(s.screen,Screen::Settings,None);return Ok(());}
        Action::Cancel=>{m.candidate=None;let pending=m.pending.take();m.status=if pending.is_some(){"Ожидание отменено. Прогресс не изменён; уже начатая запись файла может завершиться."}else{"Отменено. Прогресс не изменён."}.into();}
        Action::Save=>{let bytes=archive::encode(&p,&c)?;p.save()?;archive::atomic_write(&archive::checkpoint(),&bytes)?;m.status="Прогресс и ручная резервная копия сохранены.".into();}
        Action::Checkpoint=>stage(&mut m,&archive::checkpoint(),&c)?,
        Action::Backup=>stage(&mut m,&archive::backup(),&c)?,
        Action::Import=>transfer(&mut m,Operation::Import,&p,&c)?,
        Action::Export=>transfer(&mut m,Operation::Export,&p,&c)?,
        Action::Share=>transfer(&mut m,Operation::Share,&p,&c)?,
        Action::Confirm=>{let Some(candidate)=m.candidate.as_ref()else{return Ok(());};archive::apply_at(&candidate.profile,&p,&c,&crate::profile::path(),&archive::backup())?;let candidate=m.candidate.take().expect("candidate still present");*p=candidate.profile;f.wins=p.total_round_wins.unwrap_or(0);*controls=default();m.status="Сохранение загружено. Предыдущий прогресс сохранён в резервной копии.".into();}
    }Ok(())})();
    if let Err(e)=r{m.status=format!("Ошибка: {e}");}s.dirty=true;
}
pub fn poll(mut m:ResMut<Manager>,mut s:ResMut<Session>,c:Res<Content>){
    let Some(pending)=m.pending.as_ref()else{return;};let Ok(status)=fs::read_to_string(pending.dir.join("result"))else{return;};
    let job=m.pending.take().expect("pending still present");
    m.status=match status.as_str(){
        "ok" if job.op==Operation::Import=>match stage(&mut m,&job.dir.join("input.rfsave"),&c){Ok(())=>"Проверь данные и подтверди импорт.".into(),Err(e)=>format!("Импорт отклонён: {e}")},
        "ok"=>"Сохранение экспортировано.".into(),"chooser"=>"Файл сохранён. Открыто системное меню отправки.".into(),"exported"=>"Файл сохранён, но отправка недоступна. Его можно отправить через файловый менеджер.".into(),"cancel"=>"Выбор файла отменён.".into(),_=>"Не удалось прочитать или записать файл.".into()};
    let _=fs::remove_dir_all(job.dir);if s.screen==Screen::SaveSettings{s.dirty=true;}
}
