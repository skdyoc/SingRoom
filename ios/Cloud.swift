import Foundation
import Security
import CryptoKit

// IP 直连。校验证书链、证书上的域名和预设指纹，不跟随重定向。
private final class Trust: NSObject, URLSessionTaskDelegate, @unchecked Sendable {
    let host: String
    let fingerprint: String

    init(host: String, fingerprint: String) {
        self.host = host
        self.fingerprint = fingerprint
    }

    func urlSession(_ session: URLSession, didReceive challenge: URLAuthenticationChallenge,
                    completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        let space = challenge.protectionSpace
        guard space.authenticationMethod == NSURLAuthenticationMethodServerTrust, space.host == host,
              let trust = space.serverTrust,
              SecTrustSetPolicies(trust, SecPolicyCreateSSL(true, "www.hsjl.cloud" as CFString)) == errSecSuccess,
              SecTrustEvaluateWithError(trust, nil),
              let chain = SecTrustCopyCertificateChain(trust) as? [SecCertificate], let leaf = chain.first else {
            completionHandler(.cancelAuthenticationChallenge, nil)
            return
        }
        let digest = SHA256.hash(data: SecCertificateCopyData(leaf) as Data)
            .map { String(format: "%02X", $0) }.joined()
        guard digest == fingerprint else {
            completionHandler(.cancelAuthenticationChallenge, nil)
            return
        }
        completionHandler(.useCredential, URLCredential(trust: trust))
    }

    func urlSession(_ session: URLSession, task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse, newRequest request: URLRequest,
                    completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}

@MainActor
final class Cloud {
    private let endpoint: URL
    private let session: URLSession
    private var cookie: String?
    private let operations: Set<String> = [
        "me", "login", "register", "logout", "create", "join", "invite",
        "search", "favorites", "save", "unsave", "watch", "change"
    ]

    init() throws {
        let file = Bundle.main.url(forResource: "cloud", withExtension: "json")!
        let config = try JSONDecoder().decode([String: String].self, from: Data(contentsOf: file))
        guard let url = URL(string: config["endpoint"] ?? ""), url.scheme == "https",
              let host = url.host, let pin = config["certificate_sha256"], pin.count == 64 else {
            throw URLError(.badURL)
        }
        endpoint = url
        let settings = URLSessionConfiguration.ephemeral
        settings.httpShouldSetCookies = false
        settings.httpCookieStorage = nil
        settings.urlCache = nil
        settings.timeoutIntervalForRequest = 30
        settings.timeoutIntervalForResource = 35
        session = URLSession(configuration: settings, delegate: Trust(host: host, fingerprint: pin.uppercased()),
                             delegateQueue: nil)
    }

    func send(_ op: String, body: String) async throws -> String {
        guard operations.contains(op), body.utf8.count <= 8192 else { throw URLError(.badURL) }
        var request = URLRequest(url: endpoint.appendingPathComponent(op))
        request.httpMethod = "POST"
        request.httpBody = Data(body.utf8)
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("1", forHTTPHeaderField: "X-SingRoom")
        request.setValue(cookie, forHTTPHeaderField: "Cookie")
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse, http.mimeType == "application/json",
              let text = String(data: data, encoding: .utf8) else { throw URLError(.badServerResponse) }
        if http.statusCode == 200 {
            if op == "logout" { cookie = nil }
            if op == "login" || op == "register" {
                guard let field = http.value(forHTTPHeaderField: "Set-Cookie"),
                      let pair = field.split(separator: ";").first, pair.hasPrefix("singroom_session=")
                else { throw URLError(.badServerResponse) }
                cookie = String(pair)
            }
        }
        return "\(http.statusCode)|\(text)"
    }
}
