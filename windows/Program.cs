using System;
using System.Drawing;
using System.IO;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

class SingRoom : Form {
    readonly WebView2 view = new WebView2();
    readonly TextBox address = new TextBox();
    readonly Panel bar = new Panel();
    readonly string folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "SingRoom");
    Uri site;
    readonly bool verify;

    [STAThread]
    static void Main(string[] args) {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new SingRoom(args));
    }

    SingRoom(string[] args) {
        verify = args.Length == 2 && args[0] == "--selftest";
        if (verify) {
            ShowInTaskbar=false;
            Opacity=0;
            var timeout = new Timer { Interval=25000 };
            timeout.Tick += delegate { Environment.Exit(2); };
            timeout.Start();
        }
        Directory.CreateDirectory(folder);
        Text = "同唱 SingRoom " + Application.ProductVersion;
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        BackColor = Color.FromArgb(21,21,25);
        ForeColor = Color.White;
        Font = new Font("Microsoft YaHei UI",10);
        MinimumSize = new Size(760,520);
        Size = new Size(1240,800);
        StartPosition = FormStartPosition.CenterScreen;
        bar.Dock = DockStyle.Top;
        bar.Height = 48;
        bar.Padding = new Padding(14,10,14,6);
        var label = new Label { Dock=DockStyle.Left,Text="服务地址",Width=84,TextAlign=ContentAlignment.MiddleCenter };
        address.Dock=DockStyle.Fill;
        bool direct = verify ? args[1]=="cloud" : args.Length==0;
        address.Text=direct ? Cloud.Page : verify ? args[1] : args[0];
        bar.Visible=!direct;
        var go = new Button { Dock=DockStyle.Right,Text="连接",Width=95,FlatStyle=FlatStyle.Flat };
        go.Click += delegate { OpenSite(); };
        AcceptButton=go;
        bar.Controls.Add(address);
        bar.Controls.Add(label);
        bar.Controls.Add(go);
        view.Dock=DockStyle.Fill;
        view.DefaultBackgroundColor=BackColor;
        Controls.Add(view);
        Controls.Add(bar);
        Shown += async delegate {
            try {
                var env = await CoreWebView2Environment.CreateAsync(null, Path.Combine(folder, "Profile"));
                await view.EnsureCoreWebView2Async(env);
                var core = view.CoreWebView2;
                core.Settings.IsPasswordAutosaveEnabled = false;
                core.Settings.IsWebMessageEnabled = direct;
                if (direct) new Cloud().Attach(core, Close, new Stage(view,this));
                core.Settings.AreHostObjectsAllowed = false;
                core.NavigationStarting += (s,e) => {
                    Uri target;
                    e.Cancel=site==null || !Uri.TryCreate(e.Uri,UriKind.Absolute,out target) ||
                        target.GetLeftPart(UriPartial.Authority)!=site.GetLeftPart(UriPartial.Authority);
                };
                core.NewWindowRequested += (s,e) => {
                    e.Handled=true;
                    Uri target;
                    if (Uri.TryCreate(e.Uri,UriKind.Absolute,out target) && target.Scheme=="https" && target.Host=="search.bilibili.com")
                        System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(target.AbsoluteUri){ UseShellExecute=true });
                };
                core.ContainsFullScreenElementChanged += delegate {
                    bool full=core.ContainsFullScreenElement;
                    bar.Visible=!full && !direct;
                    FormBorderStyle=full ? FormBorderStyle.None : FormBorderStyle.Sizable;
                    WindowState=full ? FormWindowState.Maximized : FormWindowState.Normal;
                };
                await core.AddScriptToExecuteOnDocumentCreatedAsync(File.ReadAllText(Path.Combine(Application.StartupPath,"Player.js")));
                if (verify) {
                    core.NavigationCompleted += async (s,e) => {
                        if (!e.IsSuccess) Environment.Exit(3);
                        for (int i=0; i<60; i++) {
                            string ready = await core.ExecuteScriptAsync("!!document.querySelector('#login,#create,#playing')");
                            if (ready=="true") { Close(); return; }
                            await System.Threading.Tasks.Task.Delay(200);
                        }
                        Environment.Exit(4);
                    };
                }
                OpenSite();
            } catch (Exception ex) {
                if (verify) Environment.Exit(5);
                MessageBox.Show("请检查 WebView2 运行时及安装文件。\n"+ex.Message, "同唱");
            }
        };
    }

    void OpenSite() {
        Uri url;
        if (!Uri.TryCreate(address.Text.Trim(), UriKind.Absolute,out url) ||
            (url.Scheme!="https" && url.Scheme!="http") || !String.IsNullOrEmpty(url.UserInfo)) {
            MessageBox.Show("请填写可信的同唱服务器 HTTP 或 HTTPS 地址。");
            return;
        }
        if (view.CoreWebView2==null) return;
        site=url.AbsolutePath=="/" ? new Uri(url,"/ktv/") : url;
        address.Text=site.AbsoluteUri;
        view.CoreWebView2.Navigate(address.Text);
    }
}
