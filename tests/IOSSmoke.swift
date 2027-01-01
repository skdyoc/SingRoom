#if IOS_SMOKE
import WebKit

@MainActor
enum Smoke {
    static func response(_ op: String, body: String) async throws -> String {
        switch op {
        case "me":
            return #"200|{"name":"iOS","rooms":[]}"#
        case "join":
            guard let json = try JSONSerialization.jsonObject(with: Data(body.utf8)) as? [String: String],
                  json["code"] == "123456" else { throw URLError(.badURL) }
            return #"200|{"room":{"name":"SimRoom","code":"123456","version":1,"current":null,"queue":[],"history":[],"volume":66}}"#
        case "watch":
            try await Task.sleep(nanoseconds: 20_000_000_000)
            return #"200|{"room":null}"#
        default: throw URLError(.badURL)
        }
    }

    static func run(_ page: WKWebView) {
        Task {
            let folder = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            let file = folder.appendingPathComponent("smoke.txt")
            // 仅手动请求联调时检查匿名接口，测试机不接收账号或密码。
            if CommandLine.arguments.contains("--check-server") && !FileManager.default.fileExists(atPath: file.path) {
                do {
                    let reply = try await Cloud().send("me", body: "{}")
                    guard reply.hasPrefix("200|"),
                          let obj = try JSONSerialization.jsonObject(with: Data(reply.dropFirst(4).utf8)) as? [String: Any],
                          obj["name"] is NSNull else { throw URLError(.badServerResponse) }
                } catch {
                    let failure = error as NSError
                    try "failed server \(failure.domain) \(failure.code)".write(to: file, atomically: true, encoding: .utf8)
                    return
                }
            }
            for _ in 0..<50 {
                let result = try? await page.evaluateJavaScript("""
                  (() => {
                    if (!cloud?.ios || document.querySelector('[data-action="screen"]')) return 'invalid';
                    if (!document.querySelector('[data-action="scan"]')) return 'waiting';
                    if (document.querySelector('.roomtop')?.innerText.includes('SimRoom')) return 'room';
                    if (document.querySelector('#join') && !window.singroomRoom) return 'lobby';
                    return 'waiting';
                  })()
                """)
                if let state = result as? String, state == "room" || state == "lobby" {
                    try state.write(to: file, atomically: true, encoding: .utf8)
                    if state == "lobby" {
                        // 系统首次打开自定义链接会等待用户确认。模拟器直接测试同一个应用回调。
                        let application = UIApplication.shared
                        guard RoomLink.code("singroom://join/001234") == "001234",
                              RoomLink.code("https://example.org/join/123456") == nil,
                              RoomLink.code("singroom://join/123456?other") == nil,
                              let delegate = application.delegate as? AppDelegate,
                              !delegate.application(application, open: URL(string: "singroom://join/12")!),
                              delegate.application(application, open: URL(string: "singroom://join/123456")!) else {
                            try "failed invitation".write(to: file, atomically: true, encoding: .utf8)
                            return
                        }
                    }
                    return
                }
                try await Task.sleep(nanoseconds: 250_000_000)
            }
            let reason = try? await page.evaluateJavaScript("document.body.innerText.slice(0,200)")
            try "failed \(reason ?? "no document")".write(to: file, atomically: true, encoding: .utf8)
        }
    }
}
#endif
