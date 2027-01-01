import UIKit
import WebKit

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    var window: UIWindow?

    func application(_ application: UIApplication,
                     didFinishLaunchingWithOptions options: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        let window = UIWindow(frame: UIScreen.main.bounds)
        let controller = SongController()
        controller.invite = (options?[.url] as? URL).flatMap(roomCode)
        window.rootViewController = controller
        window.overrideUserInterfaceStyle = .dark
        window.makeKeyAndVisible()
        self.window = window
        return true
    }

    private func roomCode(_ url: URL) -> String? {
        RoomLink.code(url.absoluteString)
    }

    func application(_ app: UIApplication, open url: URL,
                     options: [UIApplication.OpenURLOptionsKey: Any] = [:]) -> Bool {
        guard let code = roomCode(url), let controller = window?.rootViewController as? SongController
        else { return false }
        controller.openRoom(code)
        return true
    }
}

@MainActor
private final class SongController: UIViewController, WKNavigationDelegate {
    var invite: String?
    private let index = Bundle.main.url(forResource: "index", withExtension: "html", subdirectory: "web")!
    private var page: WKWebView!
    private var bridge: Bridge!

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = UIColor(red: 21/255, green: 21/255, blue: 25/255, alpha: 1)
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        bridge = Bridge(index: index, host: self)
        config.userContentController.addScriptMessageHandler(bridge, contentWorld: .page, name: "singroom")
        page = WKWebView(frame: .zero, configuration: config)
        page.isOpaque = false
        page.backgroundColor = view.backgroundColor
        page.scrollView.contentInsetAdjustmentBehavior = .never
        page.navigationDelegate = self
        page.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(page)
        let safe = view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            page.leadingAnchor.constraint(equalTo: safe.leadingAnchor),
            page.trailingAnchor.constraint(equalTo: safe.trailingAnchor),
            page.topAnchor.constraint(equalTo: safe.topAnchor),
            page.bottomAnchor.constraint(equalTo: safe.bottomAnchor)
        ])
        loadPage()
    }

    func openRoom(_ code: String) {
        (presentedViewController as? RoomScanner)?.close()
        if invite == code && page?.isLoading == true { return }
        invite = code
        if isViewLoaded { loadPage() }
    }

    private func loadPage() {
        bridge.reset()
        let content = page.configuration.userContentController
        content.removeAllUserScripts()
        if let code = invite {
            content.addUserScript(WKUserScript(source: "window.singroomRoom='\(code)'",
                                                injectionTime: .atDocumentStart, forMainFrameOnly: true))
        }
        page.loadFileURL(index, allowingReadAccessTo: index.deletingLastPathComponent())
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { loadPage() }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { decisionHandler(.cancel); return }
        if action.targetFrame?.isMainFrame == true && url.standardizedFileURL == index.standardizedFileURL {
            decisionHandler(.allow)
        } else {
            decisionHandler(.cancel)
            if action.navigationType == .linkActivated && url.scheme == "https" &&
                url.host == "search.bilibili.com" {
                UIApplication.shared.open(url)
            }
        }
    }

    #if IOS_SMOKE
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        Smoke.run(webView)
    }
    #endif
}

@MainActor
private final class Bridge: NSObject, WKScriptMessageHandlerWithReply {
    private let index: URL
    private let client = try? Cloud()
    private var work = [String: Task<Void, Never>]()
    private var generation = 0
    private weak var host: UIViewController?
    init(index: URL, host: UIViewController) {
        self.index = index
        self.host = host
    }

    func reset() {
        generation += 1
        work.values.forEach { $0.cancel() }
        work.removeAll()
    }

    func userContentController(_ userContentController: WKUserContentController,
                               didReceive message: WKScriptMessage,
                               replyHandler: @escaping (Any?, String?) -> Void) {
        guard message.frameInfo.isMainFrame,
              message.webView?.url?.standardizedFileURL == index.standardizedFileURL,
              let text = message.body as? String, text.utf8.count < 8256
        else { replyHandler(nil, "仅允许同唱本地界面访问"); return }
        let parts = text.split(separator: "|", maxSplits: 2, omittingEmptySubsequences: false).map(String.init)
        guard parts.count == 3, let number = UInt64(parts[0]), number > 0
        else { replyHandler(nil, "无效请求"); return }
        let id = parts[0], op = parts[1], body = parts[2]
        if op == "scan" {
            guard let host else { replyHandler(nil, "无法打开相机"); return }
            RoomScanner.show(from: host) { answer in replyHandler("\(id)|\(answer)", nil) }
            return
        }
        if op == "cancel" {
            work[id]?.cancel()
            replyHandler("", nil)
            return
        }
        guard work[id] == nil, let client else { replyHandler(nil, "客户端初始化失败"); return }
        let epoch = generation
        work[id] = Task {
            defer { if generation == epoch { work[id] = nil } }
            do {
                #if IOS_SMOKE
                let answer = try await Smoke.response(op, body: body)
                #else
                let answer = try await client.send(op, body: body)
                #endif
                replyHandler("\(id)|\(answer)", nil)
            } catch {
                replyHandler(nil, "连接失败，请检查网络或更新客户端")
            }
        }
    }
}
