package io.github.skdyoc.singroom;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputType;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.Toast;

public final class MainActivity extends Activity {
    private WebView view;
    private EditText address;
    private Uri site;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.rgb(21,21,25));
        root.setOnApplyWindowInsetsListener((v,insets) -> {
            v.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                         insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets;
        });
        LinearLayout bar = new LinearLayout(this);
        address = new EditText(this);
        address.setHint("输入电脑上的点歌地址");
        address.setSingleLine();
        address.setTextSize(14);
        address.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        address.setText(getPreferences(0).getString("url", ""));
        bar.addView(address, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        Button connect = new Button(this);
        connect.setText("连接");
        connect.setOnClickListener(v -> connect());
        bar.addView(connect);
        root.addView(bar);
        view = new WebView(this);
        view.setBackgroundColor(Color.rgb(21,21,25));
        view.getSettings().setJavaScriptEnabled(true);
        view.getSettings().setDomStorageEnabled(true);
        view.getSettings().setAllowFileAccess(false);
        view.getSettings().setAllowContentAccess(false);
        view.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView w, WebResourceRequest req) {
                Uri u = req.getUrl();
                if (!req.isForMainFrame()) return false;
                if ("https".equals(u.getScheme()) && "search.bilibili.com".equals(u.getHost())) {
                    Intent open = new Intent(Intent.ACTION_VIEW, u);
                    if (open.resolveActivity(getPackageManager()) != null) startActivity(open);
                    return true;
                }
                return site == null || !site.getAuthority().equals(u.getAuthority()) ||
                       !site.getScheme().equals(u.getScheme());
            }
        });
        root.addView(view, new LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);
        if (address.length() > 0) connect();
        else view.loadDataWithBaseURL(null, "<body style='background:#151519;color:#eee;padding:24px;font:16px/1.8 sans-serif'><h1 style='color:#d6ff62'>同唱</h1>连接现场 Wi-Fi，在上方填写电脑端显示的点歌地址。<br>连接后用同唱账号登录，输入六位房间号。<p>局域网 HTTP 仅限可信网络，请使用独立密码。</p></body>", "text/html", "UTF-8", null);
    }

    private void connect() {
        String text = address.getText().toString().trim();
        if (!text.contains("://")) text = "http://" + text;
        Uri uri = Uri.parse(text);
        if (uri.getHost() == null || uri.getUserInfo() != null ||
            !("http".equals(uri.getScheme()) || "https".equals(uri.getScheme()))) {
            Toast.makeText(this, "请填写有效的点歌地址", Toast.LENGTH_SHORT).show();
            return;
        }
        String path = uri.getPath();
        if (path == null || path.isEmpty() || path.equals("/") || path.equals("/ktv"))
            uri = uri.buildUpon().path("/ktv/").build();
        site = uri;
        address.setText(site.toString());
        getPreferences(0).edit().putString("url", site.toString()).apply();
        view.loadUrl(site.toString());
        view.requestFocus();
    }

    @Override public void onBackPressed() {
        if (view.canGoBack()) view.goBack();
        else super.onBackPressed();
    }
}
