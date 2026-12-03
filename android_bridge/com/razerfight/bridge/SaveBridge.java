package com.razerfight.bridge;

import android.app.Activity;
import android.app.Fragment;
import android.content.ClipData;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import java.io.*;

/** Android Storage Access Framework adapter. All game state and validation stay in Rust. */
public final class SaveBridge extends Fragment {
    private static final String TAG = "rf-save-bridge";
    private static final int REQUEST = 761;
    private static final long LIMIT = 2L * 1024 * 1024;
    public SaveBridge() {}
    private static File dir(Activity a, String token) { return new File(new File(a.getFilesDir(), "save-transfer"), token); }
    public static void launch(Activity a, String token, String operation) {
        if (!token.matches("[0-9a-f]{32}") || !(operation.equals("import") || operation.equals("export") || operation.equals("share"))) throw new IllegalArgumentException("Invalid transfer");
        a.runOnUiThread(() -> {
            try {
                if (a.isFinishing() || (android.os.Build.VERSION.SDK_INT >= 26 && a.getFragmentManager().isStateSaved()) || a.getFragmentManager().findFragmentByTag(TAG) != null) throw new IllegalStateException("File picker unavailable or busy");
                SaveBridge f = new SaveBridge(); Bundle args = new Bundle(); args.putString("token",token); args.putString("operation",operation); f.setArguments(args);
                a.getFragmentManager().beginTransaction().add(f,TAG).commitNow();
            } catch (Exception e) { result(a,token,"error"); }
        });
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        if (state != null) return; // restored Fragment receives the original pending result
        Activity a = getActivity(); String token = getArguments().getString("token"); String op = getArguments().getString("operation");
        try {
            Intent i = new Intent(op.equals("import") ? Intent.ACTION_OPEN_DOCUMENT : Intent.ACTION_CREATE_DOCUMENT);
            i.addCategory(Intent.CATEGORY_OPENABLE);
            // Some document providers label custom extensions as octet-stream.
            i.setType(op.equals("import") ? "*/*" : "application/octet-stream");
            if (!op.equals("import")) i.putExtra(Intent.EXTRA_TITLE,"RazerFight-"+token.substring(0,12)+".rfsave");
            startActivityForResult(i, REQUEST);
        } catch (Exception e) { result(a,token,"error"); a.getFragmentManager().beginTransaction().remove(this).commitAllowingStateLoss(); }
    }
    @Override public void onActivityResult(int request, int code, Intent data) {
        super.onActivityResult(request,code,data);
        if (request != REQUEST) return;
        final Activity a=getActivity(); if(a==null)return;
        final String token=getArguments().getString("token"), op=getArguments().getString("operation");
        final Uri uri=data==null?null:data.getData();
        if(code!=Activity.RESULT_OK || uri==null) { finish(a,token,"cancel"); return; }
        // Slow document providers never block the game/UI thread.
        new Thread(() -> {
            String status="error";
            try {
                File folder=dir(a,token);
                if(op.equals("import")) {
                    File tmp=new File(folder,"input.tmp"), dest=new File(folder,"input.rfsave");
                    try(InputStream in=a.getContentResolver().openInputStream(uri); FileOutputStream out=new FileOutputStream(tmp)) {
                        if(in==null)throw new IOException("No input"); copy(in,out); out.getFD().sync();
                    }
                    if(!tmp.renameTo(dest))throw new IOException("Cannot stage input");
                } else {
                    try(InputStream in=new FileInputStream(new File(folder,"output.rfsave")); OutputStream out=a.getContentResolver().openOutputStream(uri,"wt")) {
                        if(out==null)throw new IOException("No output"); copy(in,out); out.flush();
                    }
                }
                status="ok";
            } catch (Exception e) { android.util.Log.w(TAG,"Transfer failed",e); }
            final String done=status;
            a.runOnUiThread(() -> {
                String finalStatus=done;
                if(done.equals("ok") && op.equals("share")) {
                    try {
                        Intent send=new Intent(Intent.ACTION_SEND).setType("application/octet-stream");
                        send.putExtra(Intent.EXTRA_STREAM,uri); send.setClipData(ClipData.newRawUri("RazerFight save",uri)); send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                        a.startActivity(Intent.createChooser(send,"Поделиться сохранением")); finalStatus="chooser";
                    } catch(Exception e) { finalStatus="exported"; }
                }
                finish(a,token,finalStatus);
            });
        },"rf-save-transfer").start();
    }
    private static void copy(InputStream in,OutputStream out)throws IOException {
        byte[] buf=new byte[16384]; long total=0; int n;
        while((n=in.read(buf))!=-1) { if(n==0)continue; total+=n; if(total>LIMIT)throw new IOException("Save exceeds size limit"); out.write(buf,0,n); }
    }
    private void finish(Activity a,String token,String status) {
        result(a,token,status); a.getFragmentManager().beginTransaction().remove(this).commitAllowingStateLoss();
    }
    private static void result(Activity a,String token,String status) {
        File folder=dir(a,token); File tmp=new File(folder,"result.tmp");
        try(FileOutputStream out=new FileOutputStream(tmp)){out.write(status.getBytes(java.nio.charset.StandardCharsets.UTF_8));out.getFD().sync();}
        catch(IOException e){android.util.Log.w(TAG,"Cannot write result",e);return;}
        if(!tmp.renameTo(new File(folder,"result")))android.util.Log.w(TAG,"Cannot commit result");
    }
}
