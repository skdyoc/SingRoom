using System;
using System.IO;
using System.Net;
using System.Net.Security;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.Web.WebView2.Core;

sealed class Cloud {
    public const string Host = "app.singroom.invalid";
    public const string Page = "https://" + Host + "/index.html";
    readonly CookieContainer cookies = new CookieContainer();

    static Cloud() {
        // .NET Framework 的旧版目标默认没有启用 TLS 1.2。
        ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
    }

    public void Attach(CoreWebView2 core, Action close, Stage stage) {
        var updates = new Updates();
        core.SetVirtualHostNameToFolderMapping(Host, Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"web"),
            CoreWebView2HostResourceAccessKind.Deny);
        core.WebMessageReceived += async (sender,e) => {
            if (!IsLocal(e.Source)) return;
            string message;
            try { message = e.TryGetWebMessageAsString(); } catch (ArgumentException) { return; }
            string[] parts = message.Split(new char[]{'|'},3);
            if (parts.Length!=3 || !Regex.IsMatch(parts[0],@"\A[0-9]{1,12}\z") ||
                !Regex.IsMatch(parts[1],@"\A[a-z]{1,20}\z") || parts[2].Length>8192) return;
            Action<string> respond = reply => {
                try {
                    if (IsLocal(core.Source)) core.PostWebMessageAsString(parts[0]+"|"+reply);
                } catch (InvalidOperationException) { /* 窗口已关闭。 */ }
            };
            if (parts[1]=="updatecheck" || parts[1]=="updateinstall") {
                await updates.Handle(parts[1], parts[2], respond, close);
            } else if (parts[1]=="bililogin" || parts[1]=="stage" || parts[1]=="stageclose") {
                respond(await stage.Handle(parts[1], parts[2]));
            } else {
                respond(await System.Threading.Tasks.Task.Run(() => Send(parts[1],parts[2])));
            }
        };
    }

    static bool IsLocal(string source) {
        Uri uri;
        return Uri.TryCreate(source, UriKind.Absolute, out uri) && uri.GetLeftPart(UriPartial.Path)==Page;
    }

    public static HttpWebRequest Request(Uri endpoint) {
            var request = (HttpWebRequest)WebRequest.Create(endpoint);
            request.Timeout = request.ReadWriteTimeout = 32000;
            request.AllowAutoRedirect = false;
            request.ServicePoint.ConnectionLimit = 12;
            request.ServicePoint.Expect100Continue = false;
            request.Proxy = null;
            // 固定的公网 IP 与证书指纹成对使用，同时要求系统信任链验证成功。
            request.ServerCertificateValidationCallback = (sender, cert, chain, errors) => {
                if (cert == null || (errors & ~SslPolicyErrors.RemoteCertificateNameMismatch) != 0) return false;
                using (var hash = SHA256.Create()) {
                    string actual = BitConverter.ToString(hash.ComputeHash(cert.GetRawCertData())).Replace("-","");
                    return actual == CloudConfig.Pin;
                }
            };
            return request;
    }

    string Send(string op, string data) {
        try {
            var request = Request(new Uri(CloudConfig.Endpoint+op));
            request.Method = "POST";
            request.ContentType = "application/json";
            request.Headers["X-SingRoom"] = "1";
            request.CookieContainer = cookies;
            var bytes = Encoding.UTF8.GetBytes(data);
            request.ContentLength = bytes.Length;
            using (var output = request.GetRequestStream()) output.Write(bytes,0,bytes.Length);
            HttpWebResponse response;
            try { response = (HttpWebResponse)request.GetResponse(); }
            catch (WebException ex) {
                response = ex.Response as HttpWebResponse;
                if (response == null) throw;
            }
            using (response) {
                if (!response.ContentType.StartsWith("application/json"))
                    return "502|{\"error\":\"云端暂时不可用，请稍后重试\"}";
                using (var input = new StreamReader(response.GetResponseStream(),Encoding.UTF8))
                    return ((int)response.StatusCode)+"|"+input.ReadToEnd();
            }
        } catch (Exception ex) {
            if (!(ex is WebException || ex is IOException || ex is System.Security.Authentication.AuthenticationException)) throw;
            return "503|{\"error\":\"连接失败，请检查网络或更新客户端\"}";
        }
    }
}
