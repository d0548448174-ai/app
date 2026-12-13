package com.bluejelly.yeshivazucher;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.graphics.Color;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.util.Base64;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public class MainActivity extends Activity {
    private static final int REQUEST_UPDATE_FILE = 4107;
    private static final long MAX_ARCHIVE_BYTES = 250L * 1024L * 1024L;
    private static final long MAX_IMAGE_BYTES = 20L * 1024L * 1024L;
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
        refreshPage();
    }

    private void refreshPage() {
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

    private void openUpdatePicker() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("*/*");
        intent.putExtra(Intent.EXTRA_MIME_TYPES, new String[] {
            "application/zip", "application/x-zip-compressed", "application/octet-stream"
        });
        intent.putExtra(Intent.EXTRA_TITLE, "בחר את ישיבע זוכר עדכון.zip");
        startActivityForResult(intent, REQUEST_UPDATE_FILE);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQUEST_UPDATE_FILE) return;
        if (resultCode != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        new Thread(() -> {
            try {
                importUpdate(uri);
                runOnUiThread(() -> {
                    Toast.makeText(this, "ישיבע זוכר עודכן בהצלחה", Toast.LENGTH_LONG).show();
                    if (webView != null) webView.evaluateJavascript("if(window.onImportFinished){window.onImportFinished(true);}", null);
                    refreshPage();
                });
            } catch (Exception ex) {
                String message = ex.getMessage() == null ? "לא ניתן לייבא את קובץ העדכון" : ex.getMessage();
                runOnUiThread(() -> Toast.makeText(this, message, Toast.LENGTH_LONG).show());
            }
        }).start();
    }

    private void importUpdate(Uri uri) throws Exception {
        File base = storeDirectory();
        File temp = new File(base, "update-import-temp");
        deleteTree(temp);
        if (!temp.mkdirs() && !temp.isDirectory()) throw new IOException("לא ניתן להכין תיקיית ייבוא");

        boolean foundPosts = false;
        long totalBytes = 0;
        byte[] buffer = new byte[8192];

        InputStream raw = getContentResolver().openInputStream(uri);
        if (raw == null) throw new IOException("לא ניתן לפתוח את קובץ העדכון");
        try (InputStream stream = raw;
             ZipInputStream zip = new ZipInputStream(stream)) {
            ZipEntry entry;
            while ((entry = zip.getNextEntry()) != null) {
                if (entry.isDirectory()) continue;
                String name = entry.getName();
                File destination = null;
                if ("posts.json".equals(name)) {
                    destination = new File(temp, "posts.json");
                } else if ("sync-info.txt".equals(name)) {
                    destination = new File(temp, "sync-info.txt");
                } else if (name != null && name.matches("images/[A-Za-z0-9._-]{1,160}")) {
                    File imageFolder = new File(temp, "images");
                    if (!imageFolder.exists()) imageFolder.mkdirs();
                    destination = new File(imageFolder, name.substring("images/".length()));
                } else {
                    continue;
                }

                long perFile = 0;
                try (FileOutputStream out = new FileOutputStream(destination)) {
                    int count;
                    while ((count = zip.read(buffer)) != -1) {
                        perFile += count;
                        totalBytes += count;
                        long limit = name.equals("posts.json") ? 25L * 1024L * 1024L
                            : (name.startsWith("images/") ? MAX_IMAGE_BYTES : 1024L * 1024L);
                        if (perFile > limit || totalBytes > MAX_ARCHIVE_BYTES) {
                            throw new IOException("קובץ העדכון גדול מדי");
                        }
                        out.write(buffer, 0, count);
                    }
                }
                if ("posts.json".equals(name)) foundPosts = true;
            }
        }

        File postsFile = new File(temp, "posts.json");
        if (!foundPosts || !postsFile.isFile()) {
            deleteTree(temp);
            throw new IOException("לא נמצא במארז קובץ הפרסומים");
        }
        String json = readText(postsFile, "");
        JSONObject root = new JSONObject(json);
        JSONArray posts = root.optJSONArray("posts");
        if (posts == null) {
            deleteTree(temp);
            throw new IOException("קובץ הפרסומים אינו תקין");
        }

        File imagesTemp = new File(temp, "images");
        File imagesFinal = new File(base, "images");
        if (!imagesFinal.exists()) imagesFinal.mkdirs();
        if (imagesTemp.isDirectory()) {
            File[] images = imagesTemp.listFiles();
            if (images != null) {
                for (File image : images) {
                    if (image.isFile()) copyFile(image, new File(imagesFinal, image.getName()));
                }
            }
        }
        copyFile(postsFile, new File(base, "posts.json"));
        File syncTemp = new File(temp, "sync-info.txt");
        if (syncTemp.isFile()) copyFile(syncTemp, new File(base, "sync-info.txt"));
        deleteTree(temp);
    }

    private void copyFile(File from, File to) throws IOException {
        File parent = to.getParentFile();
        if (parent != null && !parent.exists()) parent.mkdirs();
        File staging = new File(to.getParentFile(), to.getName() + ".tmp");
        try (FileInputStream in = new FileInputStream(from);
             FileOutputStream out = new FileOutputStream(staging)) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
            out.getFD().sync();
        }
        if (to.exists() && !to.delete()) throw new IOException("לא ניתן להחליף קובץ קיים");
        if (!staging.renameTo(to)) throw new IOException("לא ניתן לשמור את קובץ העדכון");
    }

    private void deleteTree(File file) {
        if (file == null || !file.exists()) return;
        if (file.isDirectory()) {
            File[] children = file.listFiles();
            if (children != null) for (File child : children) deleteTree(child);
        }
        file.delete();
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
        public void pickUpdateFile() {
            runOnUiThread(() -> openUpdatePicker());
        }

        @JavascriptInterface
        public String getImageData(String fileName) {
            if (fileName == null || !fileName.matches("[A-Za-z0-9._-]{1,160}")) return "";
            File image = new File(new File(storeDirectory(), "images"), fileName);
            try {
                if (!image.isFile() || image.length() > MAX_IMAGE_BYTES) return "";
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
                return "data:" + mime + ";base64," + Base64.encodeToString(bytes, Base64.NO_WRAP);
            } catch (IOException ex) { return ""; }
        }
    }
}
