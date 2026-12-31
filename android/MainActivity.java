package io.github.skdyoc.singroom;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.WebMessage;
import android.webkit.WebMessagePort;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MainActivity extends Activity {
    private static final String LOCAL = "https://app.singroom.invalid";
    private final ExecutorService tasks = Executors.newFixedThreadPool(6);
    private final Cloud cloud = new Cloud();
    private final Updates updates = new Updates(this);
    private WebMessagePort channel;
    private WebView view;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        view = new WebView(this);
        view.setBackgroundColor(Color.rgb(21,21,25));
        view.setOnApplyWindowInsetsListener((v,insets) -> {
            v.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                         insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets;
        });
        view.getSettings().setJavaScriptEnabled(true);
        view.getSettings().setAllowFileAccess(false);
        view.getSettings().setAllowContentAccess(false);
        view.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView w, WebResourceRequest req) {
                Uri url = req.getUrl();
                if (req.isForMainFrame() && "https".equals(url.getScheme()) &&
                    "search.bilibili.com".equals(url.getHost())) {
                    try { startActivity(new Intent(Intent.ACTION_VIEW, url)); }
                    catch (android.content.ActivityNotFoundException ignored) { }
                }
                return !localPage(url);
            }

            @Override public WebResourceResponse shouldInterceptRequest(WebView w, WebResourceRequest req) {
                Uri url = req.getUrl();
                String path = url.getPath();
                if (url.toString().startsWith(LOCAL+"/") && path != null &&
                    path.matches("/(index\\.html|app\\.js|cloud\\.js|update\\.js|style\\.css|icon\\.png)")) {
                    String type = path.endsWith(".js") ? "application/javascript" :
                        path.endsWith(".css") ? "text/css" : path.endsWith(".png") ? "image/png" : "text/html";
                    try {
                        return new WebResourceResponse(type, "UTF-8", getAssets().open(path.substring(1)));
                    } catch (IOException ignored) { }
                }
                return new WebResourceResponse("text/plain","UTF-8",new ByteArrayInputStream(new byte[0]));
            }

            @Override public void onPageStarted(WebView w, String url, Bitmap favicon) {
                // 同一文档可能多次收到加载完成通知，只有新页面才需要释放旧通道。
                if (channel!=null) channel.close();
                channel=null;
            }

            @Override public void onPageFinished(WebView w, String url) {
                if (channel!=null || !localPage(Uri.parse(url))) return;
                WebMessagePort[] ports = w.createWebMessageChannel();
                channel = ports[0];
                channel.setWebMessageCallback(new WebMessagePort.WebMessageCallback() {
                    @Override public void onMessage(WebMessagePort port, WebMessage request) {
                        String data=request.getData();
                        if (data==null || ports[0]!=channel) return;
                        if (data.matches("[0-9]{1,12}\\|update(check|install)\\|.{0,100}")) {
                            tasks.execute(() -> updates.handle(data, result -> respond(ports[0],result)));
                            return;
                        }
                        tasks.execute(() -> {
                            String result=cloud.send(data);
                            respond(ports[0],result);
                        });
                    }
                });
                w.postWebMessage(new WebMessage("singroom-init", new WebMessagePort[]{ports[1]}), Uri.parse(LOCAL));
            }
        });
        setContentView(view);
        Uri invite = getIntent().getData();
        String room = invite!=null && invite.toString().matches("singroom://join/[0-9]{6}")
            ? "?room="+invite.getLastPathSegment() : "";
        view.loadUrl(LOCAL + "/index.html" + room);
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        Uri link = intent.getData();
        if (link == null || !link.toString().matches("singroom://join/[0-9]{6}")) return;
        String code=link.getLastPathSegment();
        if (channel==null) view.loadUrl(LOCAL+"/index.html?room="+code);
        else view.evaluateJavascript("openInvitation('"+code+"')",null);
    }

    private void respond(WebMessagePort port, String result) {
        runOnUiThread(() -> {
            if (channel==port && !result.isEmpty()) port.postMessage(new WebMessage(result));
        });
    }

    private boolean localPage(Uri url) {
        return (LOCAL+"/index.html").equals(url.buildUpon().clearQuery().fragment(null).build().toString());
    }

    @Override protected void onDestroy() {
        if (channel!=null) channel.close();
        channel=null;
        tasks.shutdownNow();
        view.destroy();
        super.onDestroy();
    }
}
