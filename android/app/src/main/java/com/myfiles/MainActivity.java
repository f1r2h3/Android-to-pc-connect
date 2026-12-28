package com.myfiles;

import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.util.Base64;
import android.view.WindowManager;
import android.webkit.*;
import android.widget.*;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import java.net.*;
import java.util.Collections;

public class MainActivity extends Activity {
    private WebView web;
    private ValueCallback<Uri[]> picker;
    private String password = "";
    private int tries;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        home();
    }

    private EditText field(LinearLayout box, String hint, boolean secret) {
        EditText e = new EditText(this);
        e.setHint(hint);
        e.setSingleLine();
        if (secret) e.setInputType(0x81);
        box.addView(e);
        return e;
    }

    private Button button(LinearLayout box, String text) {
        Button v = new Button(this);
        v.setText(text);
        box.addView(v);
        return v;
    }

    private void home() {
        web = null;
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(48, 96, 48, 48);
        SharedPreferences saved = getPreferences(0);
        EditText ip = field(box, "PC address, e.g. 192.168.1.5", false);
        ip.setText(saved.getString("ip", ""));
        EditText pcPass = field(box, "PC password", true);
        button(box, "Open my PC files").setOnClickListener(v -> {
            String a = ip.getText().toString().trim();
            saved.edit().putString("ip", a).apply();
            password = pcPass.getText().toString();
            browse("http://" + a + ":8765/");
        });
        EditText mine = field(box, "New password to share this phone (8+)", true);
        Button share = button(box, "Share this phone with my PC");
        TextView status = new TextView(this);
        box.addView(status);
        share.setOnClickListener(v -> {
            if (!canReadFiles()) return;
            if (mine.length() < 8) { status.setText("Use at least 8 characters."); return; }
            try {
                if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
                Python.getInstance().getModule("phone").callAttr("start",
                        Environment.getExternalStorageDirectory().getPath(), mine.getText().toString());
                getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                share.setEnabled(false);
                status.setText("Sharing. Keep this screen open.\nOn your PC enter: " + address() + "\nUsername: me");
            } catch (Exception e) {
                status.setText("Could not start. Close the app fully and try again.");
            }
        });
        setContentView(box);
    }

    private boolean canReadFiles() {
        if (Build.VERSION.SDK_INT >= 30) {
            if (Environment.isExternalStorageManager()) return true;
            startActivity(new Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                    Uri.parse("package:" + getPackageName())));
            return false;
        }
        if (checkSelfPermission("android.permission.WRITE_EXTERNAL_STORAGE") == 0) return true;
        requestPermissions(new String[]{"android.permission.WRITE_EXTERNAL_STORAGE"}, 2);
        return false;
    }

    private String address() {
        StringBuilder out = new StringBuilder();
        try {
            for (NetworkInterface n : Collections.list(NetworkInterface.getNetworkInterfaces()))
                for (InetAddress a : Collections.list(n.getInetAddresses()))
                    if (a instanceof Inet4Address && !a.isLoopbackAddress())
                        out.append(a.getHostAddress()).append("  ");
        } catch (SocketException e) { return "this phone's IP"; }
        return out.toString();
    }

    private void browse(String url) {
        if (Build.VERSION.SDK_INT < 29) canReadFiles();
        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.setWebViewClient(new WebViewClient() {
            @Override public void onReceivedHttpAuthRequest(WebView v, HttpAuthHandler h, String host, String realm) {
                if (tries++ < 2) h.proceed("me", password);
                else { h.cancel(); toast("Wrong password"); }
            }
            @Override public void onPageFinished(WebView v, String u) { tries = 0; }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
                picker = cb;
                Intent i = p.createIntent().putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
                startActivityForResult(i, 1);
                return true;
            }
        });
        web.setDownloadListener((u, agent, disposition, type, size) -> {
            String name = Uri.parse(u).getLastPathSegment();
            DownloadManager.Request r = new DownloadManager.Request(Uri.parse(u));
            r.addRequestHeader("Authorization", "Basic "
                    + Base64.encodeToString(("me:" + password).getBytes(), Base64.NO_WRAP));
            r.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            r.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name);
            ((DownloadManager) getSystemService(DOWNLOAD_SERVICE)).enqueue(r);
            toast("Saving to Downloads: " + name);
        });
        setContentView(web);
        web.loadUrl(url);
    }

    private void toast(String t) { Toast.makeText(this, t, Toast.LENGTH_LONG).show(); }

    @Override protected void onActivityResult(int code, int result, Intent data) {
        if (code != 1 || picker == null) return;
        Uri[] files = null;
        if (result == RESULT_OK && data != null) {
            ClipData c = data.getClipData();
            if (c != null) {
                files = new Uri[c.getItemCount()];
                for (int i = 0; i < files.length; i++) files[i] = c.getItemAt(i).getUri();
            } else if (data.getData() != null) files = new Uri[]{data.getData()};
        }
        picker.onReceiveValue(files);
        picker = null;
    }

    @Override public void onBackPressed() {
        if (web == null) moveTaskToBack(true);
        else if (web.canGoBack()) web.goBack();
        else home();
    }
}
