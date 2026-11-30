package uz.inglizcha.noldan;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

/** A full-screen WebView that runs the course offline and updates its content from the internet when it can. */
public class MainActivity extends Activity {
    /** Public feed with manifest.txt and the course files (see Updater), plus a CDN mirror of the same folder. */
    static final String[] FEEDS = {
            "https://raw.githubusercontent.com/sharapovsaidrakhmon-droid/ingliz-tili-app/main/www/",
            "https://cdn.jsdelivr.net/gh/sharapovsaidrakhmon-droid/ingliz-tili-app@main/www/"};

    private WebView web;
    private Updater updater;
    private final AtomicBoolean busy = new AtomicBoolean(false);
    private String deviceId;

    /**
     * The phone's subscription ID: 8 Crockford base32 characters (XXXX-XXXX) from a hash of ANDROID_ID, which stays the
     * same for this app on this phone, also after a reinstall. Subscription codes are signed for this ID.
     */
    synchronized String deviceId() {
        if (deviceId != null) return deviceId;
        String raw = null;
        try {
            raw = Settings.Secure.getString(getContentResolver(), Settings.Secure.ANDROID_ID);
        } catch (Exception ignored) {
        }
        if (raw == null || raw.isEmpty() || "9774d56d682e549c".equals(raw)) {
            SharedPreferences p = getSharedPreferences("lic", MODE_PRIVATE);
            raw = p.getString("rnd", null);
            if (raw == null) {
                raw = UUID.randomUUID().toString();
                p.edit().putString("rnd", raw).apply();
            }
        }
        deviceId = Ids.fromRaw(raw);
        return deviceId;
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        updater = new Updater(FEEDS, getFilesDir(), 20000);
        updater.recover();
        Updater.Manifest live = updater.liveManifest(), built = bundled();
        if (live != null && built != null && live.version <= built.version) Updater.deleteTree(updater.liveDir());

        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(true);
        s.setTextZoom(100);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return openOutside(url);
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return openOutside(request.getUrl().toString());
            }
        });
        web.setWebChromeClient(new WebChromeClient());
        web.addJavascriptInterface(new Bridge(), "AndroidApp");
        setContentView(web);
        if (state == null || web.restoreState(state) == null) web.loadUrl(activeUrl());
    }

    private Updater.Manifest bundled() {
        try {
            return Updater.Manifest.parse(new String(Updater.readAll(getAssets().open("www/manifest.txt")), "UTF-8"));
        } catch (Exception e) {
            return null;
        }
    }

    /** The downloaded bundle is used only when it is newer than the one inside the APK. */
    private boolean useLive() {
        Updater.Manifest live = updater.liveManifest(), built = bundled();
        return live != null && (built == null || live.version > built.version);
    }

    private String activeUrl() {
        return useLive() ? Uri.fromFile(new File(updater.liveDir(), "index.html")).toString() : "file:///android_asset/www/index.html";
    }

    private int activeVersion() {
        Updater.Manifest m = useLive() ? updater.liveManifest() : bundled();
        return m == null ? 0 : m.version;
    }

    private int versionCode() {
        try {
            return getPackageManager().getPackageInfo(getPackageName(), 0).versionCode;
        } catch (Exception e) {
            return 0;
        }
    }

    /** Web links (the AI tutor in Claude, a new APK) open in the browser, never inside the course. */
    private boolean openOutside(String url) {
        if (url.startsWith("file:")) return false;
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
        } catch (Exception ignored) {
        }
        return true;
    }

    private void checkForUpdate() {
        if (!busy.compareAndSet(false, true)) return;
        new Thread(new Runnable() {
            @Override
            public void run() {
                String state = "error", apk = null;
                int version = 0;
                try {
                    final boolean live = useLive();
                    Updater.Manifest cur = live ? updater.liveManifest() : bundled();
                    Updater.Source src = new Updater.Source() {
                        @Override
                        public InputStream open(String path) throws IOException {
                            return live ? new FileInputStream(new File(updater.liveDir(), path)) : getAssets().open("www/" + path);
                        }
                    };
                    if (cur != null) {
                        Updater.Result r = updater.run(cur, src);
                        state = r.state == 1 ? "ready" : r.state == 0 ? "none" : r.offline ? "offline" : "error";
                        version = r.version;
                        if (r.apkCode > versionCode() && !r.apkUrl.isEmpty()) apk = r.apkUrl;
                    }
                } catch (Exception ignored) {
                }
                final String js = "window.onAppUpdate && window.onAppUpdate({\"state\":\"" + state + "\",\"version\":" + version
                        + (apk == null ? "" : ",\"apk\":" + JSONObject.quote(apk)) + "})";
                busy.set(false);
                runOnUiThread(new Runnable() {
                    @Override
                    public void run() {
                        web.evaluateJavascript(js, null);
                    }
                });
            }
        }).start();
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    /** Back closes the open sheet / lesson / tab first; only on the home screen does it leave the app. */
    @Override
    public void onBackPressed() {
        web.evaluateJavascript("(window.appBack && window.appBack()) ? 1 : 0", new ValueCallback<String>() {
            @Override
            public void onReceiveValue(String value) {
                if (!"1".equals(value)) finish();
            }
        });
    }

    @Override
    protected void onPause() {
        super.onPause();
        web.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
    }

    /** Exposed to the page as window.AndroidApp. */
    public class Bridge {
        @JavascriptInterface
        public void copy(String text) {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("Ingliz tili", text));
        }

        /** Progress mirror: the page keeps it in localStorage too, this copy survives a switch of bundle. */
        @JavascriptInterface
        public String load() {
            return getSharedPreferences("progress", MODE_PRIVATE).getString("s", "");
        }

        @JavascriptInterface
        public void store(String json) {
            if (json != null && json.length() < 2000000) getSharedPreferences("progress", MODE_PRIVATE).edit().putString("s", json).apply();
        }

        @JavascriptInterface
        public String deviceId() {
            return MainActivity.this.deviceId();
        }

        /** Text on the clipboard, so a subscription code can be pasted with one tap. */
        @JavascriptInterface
        public String paste() {
            try {
                ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                if (cm == null || !cm.hasPrimaryClip()) return "";
                ClipData c = cm.getPrimaryClip();
                if (c == null || c.getItemCount() == 0) return "";
                CharSequence t = c.getItemAt(0).coerceToText(MainActivity.this);
                return t == null ? "" : t.toString();
            } catch (Exception e) {
                return "";
            }
        }

        @JavascriptInterface
        public String info() {
            return "{\"content\":" + activeVersion() + ",\"code\":" + versionCode() + "}";
        }

        @JavascriptInterface
        public void checkUpdate() {
            checkForUpdate();
        }

        @JavascriptInterface
        public void reload() {
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    web.loadUrl(activeUrl());
                }
            });
        }
    }
}
