using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Web.Script.Serialization;

sealed class Updates {
    static readonly Uri Root = new Uri(new Uri(CloudConfig.Endpoint), "../updates/");
    bool busy;

    sealed class Envelope {
        public string payload { get; set; }
        public string signature { get; set; }
    }
    internal sealed class Release {
        public string platform { get; set; }
        public string version { get; set; }
        public string notes { get; set; }
        public string sha256 { get; set; }
        public int size { get; set; }

        public bool Newer(string current) {
            return new Version(version) > new Version(current);
        }
    }

    internal static Release Verify(string manifest) {
        var json = new JavaScriptSerializer();
        var envelope = json.Deserialize<Envelope>(manifest);
        byte[] data = Convert.FromBase64String(envelope.payload);
        using (var rsa = new RSACryptoServiceProvider(new CspParameters(24))) {
            rsa.PersistKeyInCsp = false;
            rsa.ImportParameters(new RSAParameters {
                Modulus = Convert.FromBase64String(CloudConfig.UpdateKey), Exponent = new byte[]{1,0,1}
            });
            if (!rsa.VerifyData(data, "SHA256", Convert.FromBase64String(envelope.signature)))
                throw new InvalidDataException();
        }
        var info = json.Deserialize<Release>(Encoding.UTF8.GetString(data));
        if (info.platform!="windows" || info.size<=0 || info.size>128*1024*1024 ||
            !Regex.IsMatch(info.version, @"\A(0|[1-9][0-9]{0,2})(\.(0|[1-9][0-9]{0,2})){2}\z") ||
            !Regex.IsMatch(info.sha256, @"\A[0-9a-f]{64}\z")) throw new InvalidDataException();
        return info;
    }

    // 只允许从内置更新目录取文件，禁止重定向，不携带用户会话。
    static byte[] Fetch(string name, int size, IProgress<int> progress) {
        var request = Cloud.Request(new Uri(Root, name));
        request.Timeout = request.ReadWriteTimeout = size==0 ? 10000 : 30000;
        using (var response = (HttpWebResponse)request.GetResponse()) {
            long length = response.ContentLength;
            if (response.StatusCode != HttpStatusCode.OK || length<=0 ||
                (size==0 ? length>16384 : length!=size)) throw new InvalidDataException();
            using (var input = response.GetResponseStream()) {
                var bytes = new byte[(int)length];
                int offset=0, last=-1;
                while (offset<bytes.Length) {
                    int count=input.Read(bytes,offset,Math.Min(65536,bytes.Length-offset));
                    if (count==0) throw new EndOfStreamException();
                    offset+=count;
                    int percent=(int)(100L*offset/length);
                    if (progress!=null && percent!=last) progress.Report(percent);
                    last=percent;
                }
                return bytes;
            }
        }
    }

    internal static Release Check() {
        return Verify(Encoding.UTF8.GetString(Fetch("windows.json",0,null)));
    }

    internal static void VerifyFile(Release info, Stream stream) {
        using (var sha=SHA256.Create()) {
            var hash=BitConverter.ToString(sha.ComputeHash(stream)).Replace("-","").ToLowerInvariant();
            if (stream.Length!=info.size || hash!=info.sha256) throw new InvalidDataException();
        }
    }

    internal static string Download(Release info, IProgress<int> progress) {
        string name="SingRoom-Setup-"+info.version+"-x64.exe";
        byte[] data=Fetch(name,info.size,progress);
        using (var stream=new MemoryStream(data)) VerifyFile(info,stream);
        var dir=Directory.CreateDirectory(Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"SingRoom","Updates"));
        string path=Path.Combine(dir.FullName,name);
        File.WriteAllBytes(path,data);
        return path;
    }

    internal static void Launch(Release info, string path) {
        // 保持只读锁，避免校验与启动之间文件被改写。
        using (var file=File.OpenRead(path)) {
            VerifyFile(info,file);
            var start = new ProcessStartInfo(path,
                "/SILENT /NORESTART /NOCLOSEAPPLICATIONS /NORESTARTAPPLICATIONS /SINGROOMUPDATE=1");
            start.UseShellExecute=false;
            if (Process.Start(start)==null) throw new IOException();
        }
    }

    public async Task Handle(string op, string data, Action<string> reply, Action close) {
        if (busy) { reply("409|{\"error\":\"正在检查或安装更新\"}"); return; }
        busy=true;
        try {
            var json=new JavaScriptSerializer();
            var info=await Task.Run(() => Check());
            bool available=info.Newer(CloudConfig.Version);
            if (op=="updatecheck") {
                reply("200|"+json.Serialize(new {current=CloudConfig.Version,latest=info.version,
                    info.notes,info.size,available}));
                return;
            }
            // 安装前重新获取签名清单，页面只能确认刚才看到的版本，不能指定下载地址。
            if (!available || json.Deserialize<Release>(data).version!=info.version) {
                reply("409|{\"error\":\"版本已变化，请重新检查更新\"}");
                return;
            }
            if (Process.GetProcessesByName("SingRoom").Length>1) {
                reply("409|{\"error\":\"请先关闭其他同唱窗口\"}");
                return;
            }
            var progress=new Progress<int>(value => reply("102|"+value));
            string path=await Task.Run(() => Download(info,progress));
            Launch(info,path);
            reply("200|{\"started\":true}");
            close();
        } catch (WebException) {
            reply("503|{\"error\":\"无法连接更新服务，请稍后重试\"}");
        } catch (Exception) {
            reply("500|{\"error\":\"请检查更新包签名、磁盘空间或安装权限\"}");
        } finally { busy=false; }
    }
}
