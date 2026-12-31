using System;
using System.Drawing;
using System.IO;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

// 本机独立的官方视频页和登录页共用 B 站浏览器配置。两者均不注册同唱消息通道。
sealed class Stage {
    readonly WebView2 app;
    readonly Form owner;
    readonly string script;
    readonly JavaScriptSerializer json = new JavaScriptSerializer();
    readonly Timer timer = new Timer { Interval=120 };
    Task<CoreWebView2Environment> profile;
    WebView2 player;
    Form login;
    State state;
    string key, expected;
    bool ready, reveal;
    Rectangle media, badge, bar;

    sealed class State {
        public string bv {get;set;}
        public int p {get;set;}
        public string key {get;set;}
        public int volume {get;set;}
        public int seek {get;set;}
        public bool playing {get;set;}
        public int? quality {get;set;}
        public int request {get;set;}
        public int[] viewport {get;set;}
        public int[] media {get;set;}
        public int[] badge {get;set;}
        public int[] bar {get;set;}
    }

    public Stage(WebView2 app, Form owner) {
        this.app=app;
        this.owner=owner;
        script=File.ReadAllText(Path.Combine(Application.StartupPath,"Stage.js"));
        timer.Tick += delegate { if (state!=null && state.bar!=null) Place(); };
        owner.FormClosed += delegate { timer.Dispose(); };
        app.CoreWebView2.NavigationStarting += delegate { Stop(); };
    }

    async Task Init(WebView2 browser) {
        if (profile==null) profile=CoreWebView2Environment.CreateAsync(null,
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"SingRoom","Bilibili"),
            new CoreWebView2EnvironmentOptions("--autoplay-policy=no-user-gesture-required"));
        await browser.EnsureCoreWebView2Async(await profile);
        var core=browser.CoreWebView2;
        core.Settings.AreHostObjectsAllowed=false;
        core.Settings.IsWebMessageEnabled=false;
        core.Settings.IsPasswordAutosaveEnabled=false;
        core.Settings.IsZoomControlEnabled=false;
        core.NewWindowRequested += (s,e) => e.Handled=true;
        core.DownloadStarting += (s,e) => e.Cancel=true;
    }

    async Task Login() {
        if (login!=null) { login.Activate(); return; }
        var browser=new WebView2 { Dock=DockStyle.Fill };
        var window=new Form { Text="B 站官方登录 · 登录完成后关闭此窗口刷新大屏",
            Icon=owner.Icon,StartPosition=FormStartPosition.CenterParent,Size=new Size(940,710) };
        window.Controls.Add(browser);
        login=window;
        window.FormClosed += delegate {
            login=null;
            if (player!=null && player.CoreWebView2!=null) player.Reload();
        };
        window.Show(owner);
        try {
            await Init(browser);
            browser.CoreWebView2.NavigationStarting += (s,e) => {
                Uri url;
                e.Cancel=!Uri.TryCreate(e.Uri,UriKind.Absolute,out url) || url.Scheme!="https" ||
                    !(url.Host=="bilibili.com" || url.Host.EndsWith(".bilibili.com",StringComparison.OrdinalIgnoreCase));
            };
            browser.CoreWebView2.Navigate("https://passport.bilibili.com/login");
        } catch {
            window.Close();
            throw;
        }
    }

    void Stop() {
        timer.Stop();
        state=null;
        key=null;
        ready=false;
        var old=player;
        player=null;
        if (old!=null) old.Dispose();
    }

    Rectangle Pixels(int[] source) {
        if (source==null) return Rectangle.Empty;
        double x=(double)app.Width/state.viewport[0], y=(double)app.Height/state.viewport[1];
        return new Rectangle(app.Left+(int)Math.Round(source[0]*x),app.Top+(int)Math.Round(source[1]*y),
            (int)Math.Round(source[2]*x),(int)Math.Round(source[3]*y));
    }

    // 在原生视频窗口上为同唱的房间码和悬停工具栏留出区域。
    void Place() {
        var rect=Pixels(state.media);
        var qr=Pixels(state.badge);
        var controls=Pixels(state.bar);
        bool show=!controls.IsEmpty && controls.Contains(owner.PointToClient(Cursor.Position));
        if (media==rect && badge==qr && bar==controls && reveal==show && player.Bounds==rect) return;
        media=rect;
        badge=qr;
        bar=controls;
        reveal=show;
        player.Bounds=rect;
        Region clip=null;
        if (!qr.IsEmpty) {
            clip=new Region(new Rectangle(Point.Empty, rect.Size));
            qr.Offset(-rect.Left,-rect.Top);
            clip.Exclude(qr);
            if (show) {
                controls.Offset(-rect.Left,-rect.Top);
                clip.Exclude(controls);
            }
        }
        player.Region=clip;
    }

    async Task Start() {
        var video=new WebView2 { DefaultBackgroundColor=Color.Black, Visible=false };
        player=video;
        owner.Controls.Add(video);
        video.BringToFront();
        Place();
        video.Visible=true;
        await Init(video);
        if (player!=video) return;
        var core=video.CoreWebView2;
        ulong navigation=0;
        core.NavigationStarting += (s,e) => {
            Uri target;
            e.Cancel=!Uri.TryCreate(e.Uri,UriKind.Absolute,out target) || target.Scheme!="https" ||
                target.Host!="www.bilibili.com" ||
                Regex.Replace(target.AbsolutePath,@"^/(zh-Hans|zh-Hant|en)(?=/)","")!=expected;
            if (!e.Cancel) { navigation=e.NavigationId; ready=false; }
        };
        core.NavigationCompleted += (s,e) => {
            if (video==player && e.NavigationId==navigation) ready=e.IsSuccess;
        };
        video.KeyDown += (s,e) => {
            if (e.KeyCode==Keys.Escape && app.CoreWebView2.ContainsFullScreenElement) {
                e.Handled=true;
                owner.BeginInvoke(new Action(() => app.CoreWebView2.ExecuteScriptAsync("document.exitFullscreen()")));
            }
        };
        timer.Start();
    }

    async Task<string> Sync(State data) {
        if (!Regex.IsMatch(data.bv??"", @"\ABV[a-zA-Z0-9]{10}\z") || data.p<1 || data.p>9999 ||
            data.viewport.Length!=2 || data.viewport[0]<=0 || data.viewport[1]<=0 || data.media.Length!=4)
            throw new InvalidDataException();
        state=data;
        if (player==null) await Start();
        if (state!=data || player==null) return "{}";
        Place();
        if (key!=data.key) {
            ready=false;
            key=data.key;
            expected="/video/"+data.bv+"/";
            player.CoreWebView2.Navigate("https://www.bilibili.com"+expected+"?p="+data.p);
        }
        if (!ready) return "{}";
        var args=new {data.bv,data.playing,data.volume,data.seek,data.quality,data.request};
        string result=await player.CoreWebView2.ExecuteScriptAsync(script+"("+json.Serialize(args)+")");
        return result=="null" || result.Length>2048 ? "{}" : result;
    }

    public async Task<string> Handle(string op,string data) {
        try {
            if (op=="stage") return "200|"+await Sync(json.Deserialize<State>(data));
            if (op=="bililogin") await Login();
            if (op=="stageclose") Stop();
            return "200|{}";
        } catch (Exception) {
            Stop();
            return "500|{\"error\":\"无法打开 B 站页面，请检查网络和 WebView2\"}";
        }
    }
}
