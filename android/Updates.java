package io.github.skdyoc.singroom;

import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.net.Uri;
import android.provider.Settings;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.math.BigInteger;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.MessageDigest;
import java.security.Signature;
import java.security.spec.RSAPublicKeySpec;
import java.util.Base64;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Consumer;
import javax.net.ssl.HttpsURLConnection;
import org.json.JSONObject;

final class Updates {
    private final Activity activity;
    private final AtomicBoolean busy = new AtomicBoolean();

    Updates(Activity activity) { this.activity=activity; }

    private static int code(String version) {
        if (!version.matches("(0|[1-9][0-9]{0,2})(\\.(0|[1-9][0-9]{0,2})){2}"))
            throw new IllegalArgumentException();
        int value=0;
        for (String part:version.split("\\.")) value=value*1000+Integer.parseInt(part);
        return value;
    }

    private static void fetch(String name, int size, OutputStream out, Consumer<String> reply) throws Exception {
        URL url=new URL(new URL(CloudConfig.ENDPOINT),"../updates/"+name);
        HttpsURLConnection conn=Cloud.open(url);
        try {
            conn.setUseCaches(false);
            conn.setRequestProperty("Accept-Encoding","identity");
            if (size==0) conn.setReadTimeout(10000);
            Cloud.connect(conn);
            int length=conn.getContentLength();
            if (conn.getResponseCode()!=200 || length<=0 || (size==0 ? length>16384 : length!=size))
                throw new IOException();
            try (InputStream in=conn.getInputStream()) {
                byte[] buffer=new byte[32768];
                int count=0, last=-1, n;
                while ((n=in.read(buffer))!=-1) {
                    count+=n;
                    if (count>length) throw new IOException();
                    out.write(buffer,0,n);
                    int percent=(int)(count*100L/length);
                    if (size!=0 && percent!=last) reply.accept("102|"+percent);
                    last=percent;
                }
                if (count!=length) throw new IOException();
            }
        } finally { conn.disconnect(); }
    }

    private static JSONObject check() throws Exception {
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        fetch("android.json",0,out,null);
        JSONObject envelope=new JSONObject(out.toString("UTF-8"));
        byte[] payload=Base64.getDecoder().decode(envelope.getString("payload"));
        BigInteger modulus=new BigInteger(1,Base64.getDecoder().decode(CloudConfig.UPDATE_KEY));
        Signature signature=Signature.getInstance("SHA256withRSA");
        signature.initVerify(KeyFactory.getInstance("RSA").generatePublic(
            new RSAPublicKeySpec(modulus,BigInteger.valueOf(65537))));
        signature.update(payload);
        if (!signature.verify(Base64.getDecoder().decode(envelope.getString("signature"))))
            throw new SecurityException();
        JSONObject release=new JSONObject(new String(payload,StandardCharsets.UTF_8));
        int size=release.getInt("size");
        if (!"android".equals(release.getString("platform")) || size<=0 || size>128*1024*1024 ||
            !release.getString("sha256").matches("[0-9a-f]{64}")) throw new SecurityException();
        return release;
    }

    private void download(JSONObject info, Consumer<String> reply) throws Exception {
        String version=info.getString("version");
        MessageDigest sha=MessageDigest.getInstance("SHA-256");
        File apk=UpdateProvider.file(activity);
        try (OutputStream out=new java.security.DigestOutputStream(new FileOutputStream(apk),sha)) {
            fetch("SingRoom-"+version+".apk",info.getInt("size"),out,reply);
        }
        String digest=String.format(java.util.Locale.ROOT,"%064x",new BigInteger(1,sha.digest()));
        if (!digest.equals(info.getString("sha256"))) throw new SecurityException();
        PackageInfo pkg=activity.getPackageManager().getPackageArchiveInfo(apk.getPath(),0);
        if (pkg==null || !activity.getPackageName().equals(pkg.packageName) ||
            !version.equals(pkg.versionName) || pkg.versionCode!=code(version)) throw new SecurityException();
    }

    private void launch(Intent intent, String result, Consumer<String> reply) {
        activity.runOnUiThread(() -> {
            if (activity.isFinishing() || activity.isDestroyed()) return;
            try {
                activity.startActivity(intent);
                reply.accept("200|"+result);
            } catch (RuntimeException e) {
                reply.accept("500|{\"error\":\"无法打开系统安装界面，请检查安装权限\"}");
            }
        });
    }

    void handle(String message, Consumer<String> send) {
        String[] parts=message.split("\\|",3);
        Consumer<String> reply=value -> send.accept(parts[0]+"|"+value);
        if (!busy.compareAndSet(false,true)) {
            reply.accept("409|{\"error\":\"正在检查或安装更新\"}");
            return;
        }
        try {
            JSONObject info=check();
            String version=info.getString("version");
            boolean available=code(version)>code(CloudConfig.VERSION);
            if (parts[1].equals("updatecheck")) {
                reply.accept("200|"+info.put("current",CloudConfig.VERSION).put("latest",version)
                    .put("available",available));
            } else if (!available || !version.equals(new JSONObject(parts[2]).getString("version"))) {
                reply.accept("409|{\"error\":\"版本已变化，请重新检查更新\"}");
            } else if (!activity.getPackageManager().canRequestPackageInstalls()) {
                launch(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                    Uri.parse("package:"+activity.getPackageName())),"{\"permission\":true}",reply);
            } else {
                download(info,reply);
                launch(new Intent(Intent.ACTION_VIEW).setDataAndType(UpdateProvider.URI,UpdateProvider.MIME)
                    .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION),"{\"started\":true}",reply);
            }
        } catch (SecurityException invalid) {
            reply.accept("500|{\"error\":\"更新签名或安装包校验失败，已停止安装\"}");
        } catch (Exception e) {
            reply.accept("503|{\"error\":\"请检查网络和可用空间，稍后重试\"}");
        } finally { busy.set(false); }
    }
}
