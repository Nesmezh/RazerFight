//! Android Java fragment adapter. JNI references are scoped to a single call.
#[cfg(target_os="android")]
fn with_activity<T>(f:impl FnOnce(&mut jni::JNIEnv<'_>, &jni::objects::JObject<'_>)->jni::errors::Result<T>)->Result<T,String>{
    use jni::{JavaVM,objects::JObject};
    let app=bevy::window::ANDROID_APP.get().ok_or("Android Activity not initialized")?;
    let vm=unsafe{JavaVM::from_raw(app.vm_as_ptr().cast())}.map_err(|e|e.to_string())?;
    let mut env=vm.attach_current_thread().map_err(|e|e.to_string())?;
    // Bevy holds the Activity reference; borrow it without deleting it.
    let activity=unsafe{JObject::from_raw(app.activity_as_ptr().cast())};
    let result=env.with_local_frame(32,|env|f(env,&activity));
    if env.exception_check().unwrap_or(false){let _=env.exception_describe();let _=env.exception_clear();return Err("Android file interface failed".into());}
    result.map_err(|e|e.to_string())
}
#[cfg(target_os="android")]
pub fn files_dir()->Result<std::path::PathBuf,String>{
    with_activity(|env,a|{
        let file=env.call_method(a,"getFilesDir","()Ljava/io/File;",&[])?.l()?;
        let path=env.call_method(&file,"getAbsolutePath","()Ljava/lang/String;",&[])?.l()?;
        let string=jni::objects::JString::from(path);let s:String=env.get_string(&string)?.into();Ok(s.into())
    })
}
#[cfg(target_os="android")]
pub fn launch(token:&str,op:&str)->Result<(),String>{
    use jni::objects::{JClass,JObject,JValue};
    with_activity(|env,a|{
        let loader=env.call_method(a,"getClassLoader","()Ljava/lang/ClassLoader;",&[])?.l()?;
        let name=JObject::from(env.new_string("com.razerfight.bridge.SaveBridge")?);
        let class=JClass::from(env.call_method(&loader,"loadClass","(Ljava/lang/String;)Ljava/lang/Class;",&[JValue::Object(&name)])?.l()?);
        let token=JObject::from(env.new_string(token)?);let op=JObject::from(env.new_string(op)?);
        env.call_static_method(&class,"launch","(Landroid/app/Activity;Ljava/lang/String;Ljava/lang/String;)V",&[JValue::Object(a),JValue::Object(&token),JValue::Object(&op)])?;Ok(())
    })
}
