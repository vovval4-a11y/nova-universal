package com.nova.memory;

import android.app.Activity;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Intent;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.net.Uri;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.view.ViewGroup;
import android.graphics.Color;

import androidx.documentfile.provider.DocumentFile;
import androidx.webkit.WebViewAssetLoader;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;

public class MainActivity extends Activity {
    private static final int PICK_TREE = 4102;
    private static final int PICK_FILES = 4103;
    private android.webkit.ValueCallback<Uri[]> filePathCallback;
    private static final int MAX_FILES = 2500;
    private static final int MAX_BYTES = 8 * 1024 * 1024;
    private WebView web;
    private SQLiteDatabase indexDb;
    private WebViewAssetLoader assetLoader;

    @Override public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setStatusBarColor(Color.rgb(11, 14, 22));
        getWindow().setNavigationBarColor(Color.rgb(11, 14, 22));
        indexDb = openOrCreateDatabase("nova_mobile_index.db", MODE_PRIVATE, null);
        indexDb.execSQL("CREATE TABLE IF NOT EXISTS indexed_files (" +
            "uri TEXT PRIMARY KEY, root_uri TEXT NOT NULL, name TEXT NOT NULL, " +
            "path TEXT NOT NULL, content TEXT NOT NULL, modified INTEGER, size INTEGER, scan_id TEXT)");
        indexDb.execSQL("CREATE INDEX IF NOT EXISTS idx_mobile_root ON indexed_files(root_uri)");

        assetLoader = new WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this))
            .build();
        web = new WebView(this);
        web.setLayoutParams(new ViewGroup.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setSupportZoom(false);
        web.addJavascriptInterface(new AndroidFilesBridge(), "NOVAAndroid");
        web.setWebViewClient(new WebViewClient() {
            @Override public android.webkit.WebResourceResponse shouldInterceptRequest(
                WebView view, WebResourceRequest request) {
                return assetLoader.shouldInterceptRequest(request.getUrl());
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view,
                android.webkit.ValueCallback<Uri[]> callback,
                FileChooserParams params) {
                if (filePathCallback != null) filePathCallback.onReceiveValue(null);
                filePathCallback = callback;
                try {
                    Intent intent = params.createIntent();
                    startActivityForResult(intent, PICK_FILES);
                    return true;
                } catch (Exception ex) {
                    filePathCallback = null;
                    return false;
                }
            }
        });
        setContentView(web);
        web.loadUrl("https://appassets.androidplatform.net/assets/index.html");
    }

    private class AndroidFilesBridge {
        @JavascriptInterface public void pickFolder() {
            runOnUiThread(() -> {
                Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
                intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION |
                    Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION |
                    Intent.FLAG_GRANT_PREFIX_URI_PERMISSION);
                startActivityForResult(intent, PICK_TREE);
            });
        }

        @JavascriptInterface public String searchFiles(String query) {
            JSONArray results = new JSONArray();
            if (query == null || query.trim().isEmpty()) return results.toString();
            String[] terms = query.trim().split("\\s+");
            StringBuilder where = new StringBuilder();
            java.util.ArrayList<String> args = new java.util.ArrayList<>();
            for (String term : terms) {
                if (term.length() < 2) continue;
                if (where.length() > 0) where.append(" AND ");
                where.append("(name LIKE ? OR path LIKE ? OR content LIKE ?)");
                String like = "%" + term.replace("%", "") + "%";
                args.add(like); args.add(like); args.add(like);
                if (args.size() >= 24) break;
            }
            if (where.length() == 0) return results.toString();
            Cursor cursor = indexDb.rawQuery(
                "SELECT name,path,content,modified,size FROM indexed_files WHERE " +
                where + " ORDER BY modified DESC LIMIT 30", args.toArray(new String[0]));
            try {
                while (cursor.moveToNext()) {
                    JSONObject item = new JSONObject();
                    String content = cursor.getString(2);
                    String excerpt = content.length() > 240 ? content.substring(0,240) : content;
                    item.put("name", cursor.getString(0));
                    item.put("path", cursor.getString(1));
                    item.put("excerpt", excerpt);
                    item.put("modified", cursor.getLong(3));
                    item.put("size", cursor.getLong(4));
                    results.put(item);
                }
            } catch (Exception ignored) {
            } finally { cursor.close(); }
            return results.toString();
        }

        @JavascriptInterface public int getIndexedFileCount() {
            Cursor c = indexDb.rawQuery("SELECT COUNT(*) FROM indexed_files", null);
            try { return c.moveToFirst() ? c.getInt(0) : 0; }
            finally { c.close(); }
        }
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == PICK_FILES) {
            if (filePathCallback != null) {
                Uri[] results = null;
                if (resultCode == RESULT_OK && data != null) {
                    if (data.getClipData() != null) {
                        int n = data.getClipData().getItemCount();
                        results = new Uri[n];
                        for (int i = 0; i < n; i++) results[i] = data.getClipData().getItemAt(i).getUri();
                    } else if (data.getData() != null) {
                        results = new Uri[]{data.getData()};
                    }
                }
                filePathCallback.onReceiveValue(results);
                filePathCallback = null;
            }
            return;
        }
        if (requestCode != PICK_TREE || resultCode != RESULT_OK || data == null || data.getData() == null) return;
        Uri treeUri = data.getData();
        int flags = data.getFlags() & (Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
        try { getContentResolver().takePersistableUriPermission(treeUri, flags); }
        catch (Exception ignored) { }
        new Thread(() -> {
            String scanId = UUID.randomUUID().toString();
            int[] counts = new int[]{0};
            boolean complete = true;
            try {
                DocumentFile root = DocumentFile.fromTreeUri(this, treeUri);
                if (root == null || !root.canRead()) throw new IllegalStateException("Folder cannot be read");
                scanDirectory(root, root.getName() == null ? "Selected folder" : root.getName(),
                    treeUri.toString(), scanId, counts, 0);
                if (counts[0] < MAX_FILES) {
                    indexDb.delete("indexed_files", "root_uri=? AND (scan_id IS NULL OR scan_id<>?)",
                        new String[]{treeUri.toString(), scanId});
                } else complete = false;
                final boolean finished = complete;
                runOnUiThread(() -> {
                    try {
                        JSONObject payload = new JSONObject();
                        payload.put("folder", root.getName());
                        payload.put("indexed", counts[0]);
                        payload.put("complete", finished);
                        web.evaluateJavascript("window.onAndroidFolderIndexed && window.onAndroidFolderIndexed(" +
                            JSONObject.quote(payload.toString()) + ")", null);
                    } catch (Exception ignored) { }
                });
            } catch (Exception ex) {
                runOnUiThread(() -> web.evaluateJavascript(
                    "window.onAndroidFolderIndexError && window.onAndroidFolderIndexError(" +
                    JSONObject.quote(ex.getMessage() == null ? "Indexing failed" : ex.getMessage()) + ")", null));
            }
        }).start();
    }

    private void scanDirectory(DocumentFile folder, String relative, String rootUri,
                               String scanId, int[] count, int depth) {
        if (depth > 20 || count[0] >= MAX_FILES) return;
        for (DocumentFile item : folder.listFiles()) {
            if (count[0] >= MAX_FILES) return;
            String name = item.getName() == null ? "unnamed" : item.getName();
            if (name.startsWith(".")) continue;
            String path = relative + "/" + name;
            if (item.isDirectory()) {
                scanDirectory(item, path, rootUri, scanId, count, depth + 1);
            } else if (item.isFile() && supported(name) && item.length() <= MAX_BYTES) {
                String text = readText(item.getUri());
                ContentValues values = new ContentValues();
                values.put("uri", item.getUri().toString());
                values.put("root_uri", rootUri);
                values.put("name", name);
                values.put("path", path);
                values.put("content", text);
                values.put("modified", item.lastModified());
                values.put("size", item.length());
                values.put("scan_id", scanId);
                indexDb.insertWithOnConflict("indexed_files", null, values, SQLiteDatabase.CONFLICT_REPLACE);
                count[0]++;
            }
        }
    }

    private boolean supported(String name) {
        String n = name.toLowerCase();
        return n.endsWith(".txt") || n.endsWith(".md") || n.endsWith(".csv") ||
            n.endsWith(".json") || n.endsWith(".log") || n.endsWith(".html") || n.endsWith(".htm");
    }

    private String readText(Uri uri) {
        try (InputStream input = getContentResolver().openInputStream(uri);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            if (input == null) return "";
            byte[] buffer = new byte[8192];
            int total = 0, read;
            while ((read = input.read(buffer)) != -1 && total < 1024 * 1024) {
                int allowed = Math.min(read, 1024 * 1024 - total);
                output.write(buffer, 0, allowed);
                total += allowed;
                if (allowed < read) break;
            }
            return new String(output.toByteArray(), StandardCharsets.UTF_8);
        } catch (Exception ex) { return ""; }
    }

    @Override public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override protected void onDestroy() {
        if (web != null) {
            web.loadUrl("about:blank"); web.stopLoading(); web.destroy(); web = null;
        }
        if (indexDb != null) { indexDb.close(); indexDb = null; }
        super.onDestroy();
    }
}
