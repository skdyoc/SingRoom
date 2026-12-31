package io.github.skdyoc.singroom;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.util.Locale;
import javax.net.ssl.HttpsURLConnection;

final class Cloud {
    private volatile String cookie = "";

    // 使用系统信任链，额外核对预设 IP 所对应的服务器证书。
    private static boolean pinned(Certificate certificate) {
        try {
            ((X509Certificate) certificate).checkValidity();
            byte[] sha = MessageDigest.getInstance("SHA-256").digest(certificate.getEncoded());
            StringBuilder hex = new StringBuilder();
            for (byte b : sha) hex.append(String.format(Locale.ROOT, "%02X", b & 255));
            return CloudConfig.PIN.contentEquals(hex);
        } catch (Exception invalid) {
            return false;
        }
    }

    static HttpsURLConnection open(URL endpoint) throws IOException {
        HttpsURLConnection conn = (HttpsURLConnection) endpoint.openConnection();
        conn.setHostnameVerifier((host, session) -> {
            try {
                return endpoint.getHost().equals(host) && pinned(session.getPeerCertificates()[0]);
            } catch (IOException invalid) {
                return false;
            }
        });
        conn.setInstanceFollowRedirects(false);
        conn.setConnectTimeout(6000);
        conn.setReadTimeout(29000);
        return conn;
    }

    static void connect(HttpsURLConnection conn) throws IOException {
        conn.connect();
        if (!pinned(conn.getServerCertificates()[0])) throw new IOException("证书已变更");
    }

    String send(String message) {
        String[] parts = message.split("\\|", 3);
        if (parts.length != 3 || !parts[0].matches("[0-9]{1,12}") ||
            !parts[1].matches("[a-z]{1,20}") || parts[2].length() > 8192) return "";
        String id = parts[0]+"|";
        HttpsURLConnection conn = null;
        try {
            URL endpoint = new URL(CloudConfig.ENDPOINT + parts[1]);
            conn = open(endpoint);
            conn.setDoOutput(true);
            conn.setRequestMethod("POST");
            conn.setRequestProperty("Content-Type","application/json");
            conn.setRequestProperty("X-SingRoom","1");
            if (!cookie.isEmpty()) conn.setRequestProperty("Cookie", cookie);
            byte[] data = parts[2].getBytes(StandardCharsets.UTF_8);
            conn.setFixedLengthStreamingMode(data.length);
            connect(conn);
            try (OutputStream out=conn.getOutputStream()) { out.write(data); }
            int code = conn.getResponseCode();
            String header = conn.getHeaderField("Set-Cookie");
            if (header != null && header.startsWith("singroom_session=")) cookie = header.split(";",2)[0];
            if (parts[1].equals("logout") && code == 200) cookie = "";
            if (conn.getContentType()==null || !conn.getContentType().startsWith("application/json"))
                throw new IOException("无效响应");
            try (InputStream in=code>=400 ? conn.getErrorStream() : conn.getInputStream()) {
                if (in==null) throw new IOException("空响应");
                ByteArrayOutputStream result = new ByteArrayOutputStream();
                byte[] buffer = new byte[8192];
                int n;
                while ((n=in.read(buffer)) != -1) result.write(buffer,0,n);
                return id+code+"|"+result.toString("UTF-8");
            }
        } catch (IOException | IllegalStateException e) {
            return id+"503|{\"error\":\"连接失败，请检查网络或更新客户端\"}";
        } finally {
            if (conn!=null) conn.disconnect();
        }
    }
}
