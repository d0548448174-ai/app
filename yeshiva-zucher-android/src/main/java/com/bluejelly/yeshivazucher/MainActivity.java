package com.bluejelly.yeshivazucher;

import android.app.Activity;
import android.graphics.Color;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.util.Base64;
import java.io.File;
import java.io.FileInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.Locale;

public class MainActivity extends Activity {
    private WebView webView;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setStatusBarColor(Color.rgb(18, 47, 63));
        getWindow().setNavigationBarColor(Color.rgb(18, 47, 63));
        webView = new WebView(this);
        webView.setBackgroundColor(Color.rgb(245, 247, 248));
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(false);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setDefaultTextEncodingName("UTF-8");
        webView.setWebChromeClient(new WebChromeClient());
        webView.setWebViewClient(new WebViewClient());
        webView.addJavascriptInterface(new AppBridge(), "NativeApp");
        setContentView(webView);
        webView.loadUrl("file:///android_asset/index.html");
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (webView != null) webView.postDelayed(() ->
            webView.evaluateJavascript("if(window.refreshFromDevice){window.refreshFromDevice();}", null), 250);
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) webView.goBack();
        else super.onBackPressed();
    }

    private File storeDirectory() {
        File base = getExternalFilesDir(null);
        if (base == null) base = getFilesDir();
        if (!base.exists()) base.mkdirs();
        return base;
    }

    private String readText(File file, String fallback) {
        if (!file.exists() || !file.isFile()) return fallback;
        try (FileInputStream in = new FileInputStream(file);
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
            return out.toString("UTF-8");
        } catch (Exception ex) { return fallback; }
    }

    private class AppBridge {
        @JavascriptInterface
        public String getPostsJson() {
            return readText(new File(storeDirectory(), "posts.json"),
                "{\"title\":\"ישיבע זוכר\",\"updatedAt\":null,\"posts\":[]}");
        }

        @JavascriptInterface
        public String getLastSync() {
            return readText(new File(storeDirectory(), "sync-info.txt"), "");
        }

        @JavascriptInterface
        public String getImageData(String fileName) {
            if (fileName == null || !fileName.matches("[A-Za-z0-9._-]{1,160}")) return "";
            File image = new File(new File(storeDirectory(), "images"), fileName);
            try {
                if (!image.isFile() || image.length() > 10L * 1024L * 1024L) return "";
                byte[] bytes;
                try (FileInputStream in = new FileInputStream(image);
                     ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                    byte[] buffer = new byte[8192];
                    int count;
                    while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
                    bytes = out.toByteArray();
                }
                String lower = fileName.toLowerCase(Locale.ROOT);
                String mime = lower.endsWith(".png") ? "image/png" :
                    lower.endsWith(".webp") ? "image/webp" :
                    lower.endsWith(".gif") ? "image/gif" : "image/jpeg";
                return "data:" + mime + ";base64;" + Base64.encodeToString(bytes, Base64.NO_WRAP);
            } catch (IOException ex) { return ""; }
        }
    }
}
