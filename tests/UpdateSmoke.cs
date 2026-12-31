using System;
using System.IO;
using System.Web.Script.Serialization;

class UpdateSmoke {
    static void Require(bool ok) {
        if (!ok) throw new InvalidDataException("更新校验没有按预期执行");
    }

    static void Reject(Action action) {
        try { action(); }
        catch (InvalidDataException) { return; }
        throw new Exception("接受了无效更新");
    }

    static void Main(string[] args) {
        var json = new JavaScriptSerializer();
        string raw=File.ReadAllText("dist/windows.json");
        var release=Updates.Verify(raw);
        Require(release.version==CloudConfig.Version && !release.Newer(CloudConfig.Version));
        Require(release.Newer("0.0.0") && !release.Newer("999.0.0"));
        var envelope=json.Deserialize<System.Collections.Generic.Dictionary<string,string>>(raw);
        byte[] data=Convert.FromBase64String(envelope["payload"]);
        data[10]^=1;
        envelope["payload"]=Convert.ToBase64String(data);
        Reject(() => Updates.Verify(json.Serialize(envelope)));
        Reject(() => Updates.Verify(File.ReadAllText("dist/android.json")));
        var bytes=File.ReadAllBytes("dist/SingRoom-Setup-"+release.version+"-x64.exe");
        Updates.VerifyFile(release,new MemoryStream(bytes));
        bytes[0]^=1;
        Reject(() => Updates.VerifyFile(release,new MemoryStream(bytes)));
        Console.WriteLine("Signature, platform, downgrade and package validation OK");
        if (args.Length==1 && args[0]=="--online") {
            var live=Updates.Check();
            Require(live.version==release.version && live.sha256==release.sha256);
            string path=Updates.Download(live,null);
            using (var file=File.OpenRead(path)) Updates.VerifyFile(live,file);
            Console.WriteLine("Signed live check and download OK");
        }
    }
}
