import UIKit
import AVFoundation

enum RoomLink {
    static func code(_ raw: String) -> String? {
        guard raw.range(of: #"\Asingroom://join/[0-9]{6}\z"#, options: .regularExpression) != nil else { return nil }
        return String(raw.suffix(6))
    }
}

// 只启用二维码元数据输出，预览帧不交给网页，也不写入相册。
@MainActor
final class RoomScanner: UIViewController, AVCaptureMetadataOutputObjectsDelegate {
    private let camera = AVCaptureSession()
    private let worker = DispatchQueue(label: "io.github.skdyoc.singroom.scan")
    private let preview = AVCaptureVideoPreviewLayer()
    private let prompt = UILabel()
    private var onFinish: ((String) -> Void)?
    private var started = false

    static func show(from host: UIViewController, reply: @escaping (String) -> Void) {
        guard host.presentedViewController == nil else {
            reply(#"409|{"error":"请先关闭当前窗口"}"#)
            return
        }
        let scanner = RoomScanner()
        scanner.onFinish = reply
        scanner.modalPresentationStyle = .fullScreen
        host.present(scanner, animated: true)
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black
        preview.videoGravity = .resizeAspectFill
        view.layer.addSublayer(preview)
        prompt.text = "请对准同唱大屏的房间二维码"
        prompt.textAlignment = .center
        prompt.numberOfLines = 0
        prompt.textColor = .white
        prompt.backgroundColor = UIColor.black.withAlphaComponent(0.7)
        let cancel = UIButton(type: .system)
        cancel.setTitle("取消扫码", for: .normal)
        cancel.setTitleColor(.white, for: .normal)
        cancel.backgroundColor = UIColor.black.withAlphaComponent(0.75)
        cancel.layer.cornerRadius = 14
        cancel.addTarget(self, action: #selector(close), for: .touchUpInside)
        for item in [prompt, cancel] as [UIView] {
            item.translatesAutoresizingMaskIntoConstraints = false
            view.addSubview(item)
        }
        let safe = view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            prompt.topAnchor.constraint(equalTo: safe.topAnchor, constant: 20),
            prompt.leadingAnchor.constraint(equalTo: safe.leadingAnchor),
            prompt.trailingAnchor.constraint(equalTo: safe.trailingAnchor),
            prompt.heightAnchor.constraint(greaterThanOrEqualToConstant: 54),
            cancel.centerXAnchor.constraint(equalTo: safe.centerXAnchor),
            cancel.bottomAnchor.constraint(equalTo: safe.bottomAnchor, constant: -32),
            cancel.widthAnchor.constraint(equalToConstant: 154),
            cancel.heightAnchor.constraint(equalToConstant: 50)
        ])
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        preview.frame = view.bounds
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        guard !started else { return }
        started = true
        Task {
            let allowed = await AVCaptureDevice.requestAccess(for: .video)
            guard onFinish != nil else { return }
            guard allowed else {
                finish(#"403|{"error":"请在系统设置中允许同唱使用相机，或输入六位房间号"}"#)
                return
            }
            let output = AVCaptureMetadataOutput()
            guard let device = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .back),
                  let input = try? AVCaptureDeviceInput(device: device), camera.canAddInput(input) else {
                unavailable()
                return
            }
            camera.addInput(input)
            guard camera.canAddOutput(output) else { unavailable(); return }
            camera.addOutput(output)
            guard output.availableMetadataObjectTypes.contains(.qr) else { unavailable(); return }
            output.setMetadataObjectsDelegate(self, queue: .main)
            output.metadataObjectTypes = [.qr]
            preview.session = camera
            let session = camera
            worker.async { session.startRunning() }
        }
    }

    func metadataOutput(_ output: AVCaptureMetadataOutput, didOutput objects: [AVMetadataObject],
                        from connection: AVCaptureConnection) {
        for case let item as AVMetadataMachineReadableCodeObject in objects {
            if let raw = item.stringValue, let code = RoomLink.code(raw) {
                finish("200|{\"code\":\"\(code)\"}")
                return
            }
        }
        prompt.text = "不是同唱房间码，请对准大屏右上角"
    }

    private func unavailable() {
        finish(#"503|{"error":"相机不可用，请输入六位房间号"}"#)
    }

    @objc func close() { finish("200|{}") }

    private func finish(_ result: String) {
        guard let callback = onFinish else { return }
        onFinish = nil
        let session = camera
        worker.async { session.stopRunning() }
        dismiss(animated: true) { callback(result) }
    }
}
