# 同唱 SingRoom

现场聚会用的自托管点歌台。电脑接电视或投影，一台设备打开大屏，其余人用手机点歌。每个人都有独立账号，**同一个房间里所有人权限相同**。任何人都可以控制播放、调整顺序或移除任意待唱歌曲。

[Windows 安装包](https://github.com/skdyoc/SingRoom/releases/download/v0.4.2/SingRoom-Setup-0.4.2-x64.exe) · [安卓 APK](https://github.com/skdyoc/SingRoom/releases/download/v0.4.2/SingRoom-0.4.2.apk) · [iPhone 自签 IPA](https://github.com/skdyoc/SingRoom/releases/download/v0.4.2/SingRoom-0.4.2-iOS-unsigned.ipa) · [版本记录](CHANGELOG.md)

## 开始唱

1. iPhone 用户请先阅读下方签名说明。Windows 和 Android 安装最新版本后可在软件内更新。支持手机与电脑同时登录同一账号。发行包已预设私人聚会服务器，注册需向组织者索取邀请码。安装包不含账号、邀请码或私钥。
2. 用各自的同唱账号登录，任意一人创建房间。手机可以使用移动流量，电脑和手机分别通过互联网连接云端，无需同一个 Wi-Fi、端口转发或 VPN。
3. 电脑进入房间后点击「大屏模式」。朋友在安卓或 iPhone 同唱里点「扫码进房」，对准电脑右上角的二维码。登录页可先扫码，登录成功后自动进房。大厅和房间内也能扫码。完全退出后需要重新登录。
4. 输入歌名、歌手、BV 号或 B 站分享链接。点「选版本」选择分 P，可填写同一视频的伴奏分 P 序号，或另一条伴奏视频完整链接。若搜索不可用，选择「手动点歌」填写标题及 BV 号。
5. 每个房间可排 1000 首待唱，同一个人也可点满。正在播放的歌和最近 50 首已唱记录不占待唱名额。大家都能置顶、上移、下移、移除、切歌、重唱、暂停、继续、调音量或前后跳 10 秒。每个账号都可收藏、再点。

## 大屏与画质

- 电脑端点击「B 站登录」，在本机的 B 站官方页面完成登录，再关闭登录窗口。建议在开唱前操作，关窗会刷新当前视频。同唱只向房间同步画质选项和当前选择。共用电脑请在使用后退出 B 站账号。
- 在电脑打开「大屏模式」。等待视频加载，在手机「正在唱」下方点「画质」，选择该视频提供的档位。登录和会员权益由 B 站核验，页面变化可能影响控制。手机显示的是播放器当前选择，自动档的实际分辨率会随网络变化。
- 全屏右上角保留一个房间码，点击可放大，再点缩小。安装包另行下载。请在同唱内扫码，系统相机可能无法识别自定义链接。
- 只有打开扫码界面时才会请求相机权限。图像在设备本地识别，不保存或上传。仅接受带六位房间号的 `singroom://join/` 邀请。没有相机或不授权时可在大厅手动输入六位房间号。
- 搜索框有内容时，点右侧「×」清空关键词和结果，直接继续输入。

## iPhone 安装与使用

1. 下载 `SingRoom-0.4.2-iOS-unsigned.ipa` 并核对该版本的 SHA-256。这个包供自行签名，不能直接在 Safari 中安装。
2. 使用你们自己的 Apple 签名证书和匹配的描述文件签名。默认 Bundle ID 为 `io.github.skdyoc.singroom`。使用 Ad Hoc 时，请将目标 iPhone 注册到团队并包含在[描述文件](https://developer.apple.com/help/account/provisioning-profiles/create-an-ad-hoc-provisioning-profile/)中。使用自己的应用标识时，保留 `singroom` URL Scheme，后续更新沿用同一标识和团队。
3. 将签名后的 IPA 安装到 iOS 16 或更高版本的 iPhone。登录后可点「最近去过」，输入六位房间号，或在同唱里点「扫码进房」。播放仍由 Windows 电脑负责。
4. 自签版更新需要重新签名并覆盖安装。请勿将签名私钥、描述文件、Apple 账号或邀请码上传到公开仓库。

## Windows 和 Android 软件内更新

启动时自动检查更新，在前台运行期间每 6 小时再检查一次。也可以在登录页、大厅或点歌页点击顶部的循环箭头。无需登录。发现新版本时可选「稍后」，确认「下载并安装」后才会下载。大屏播放时隐藏版本提示。

- Windows 完成校验后关闭同唱、安装并重新启动。更新会中断播放，建议在聚会前后操作。先关闭多余的同唱窗口。
- Android 首次更新时，按系统提示允许同唱安装应用，返回同唱后再次点击「下载并安装」，在系统安装界面确认。安装完成后重新打开应用。
- 在 Windows 大屏点击顶部「全屏」，移到顶部可退出全屏。换歌后保留大屏全屏状态。

## 支持范围

| 终端 | 用途 |
|---|---|
| Windows 10/11 x64，安装 WebView2 Runtime | 点歌及大屏。播放器页面提供可控制的视频元素时，支持播完切歌、暂停、继续、音量和快进快退。首次有声播放可能需要手动点击。 |
| Android 8+，近期版本系统 WebView | 移动数据或 Wi-Fi 点歌和遥控。APK 使用项目证书签名。 |
| iPhone，iOS 16+ | 移动数据或 Wi-Fi 点歌和遥控。发布的 IPA 需要自行签名安装。 |
| 移动或桌面浏览器 | 适用于独立部署的网页点歌台。云端默认仅开放客户端 API。浏览器大屏需手动切歌，音量和暂停请直接操作播放器。 |

Windows 内置点歌台在独立的本机 WebView2 配置中打开 B 站官方视频页，网页部署使用 [B 站外链播放器](https://player.bilibili.com/)。服务器只读取公开元数据并保存歌单，不收集 B 站账号密码，不下载、转换或转发音视频。搜索和短链接解析依赖第三方服务，可能受网络、限流和接口变化影响。部分视频不支持站外播放。仅使用有权使用的内容。

原唱与伴奏需各自选择版本，切换会从头播放。字幕取决于视频本身。当前不提供 AI 消音、独立歌词同步、麦克风混响、升降调或打分。Windows 安装包没有 Authenticode 签名，下载后请核对 SHA-256。

## 服务端

移动端与桌面端均将界面资源打入安装包。云端只需开放 HTTPS 接口，由各客户端校验服务器的证书链和预设证书指纹。登录后可以关闭播放电脑继续点歌，电脑重新进房时同步当前队列。

自行部署时在 Nginx 的 http 块中载入 `deploy/singroom-limits.conf`，在已有 HTTPS server 块中载入 `deploy/singroom-api.conf`。服务启用 `--secure`，systemd 可使用 `deploy/secure.conf` 作为 drop-in。检查配置和证书再重载。将自己服务器的 HTTPS 地址与叶证书 SHA-256 指纹写入 `cloud.json`，重新构建两端。证书更换前应准备新安装包，旧指纹不匹配时客户端将拒绝连接。

Python 3.10+，单进程 aiohttp 和 SQLite。以下命令从仓库根目录执行。

```sh
python -m venv .venv
# Windows 使用 .venv/Scripts/python.exe，Linux 使用 .venv/bin/python
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m server.main
```

默认服务地址 `http://127.0.0.1:8786/ktv/`。首次启动在 `data/invite.txt` 生成注册邀请码。数据保存在 `data/singroom.db`，不要上传这两个文件。重启后房间和收藏仍然存在。把邀请码换成至少 8 位的随机字符串并重启即可轮换，不影响已注册账号。

- 可信局域网可用 `--host` 绑定电脑的局域网地址。HTTP 不加密，请使用独立密码。不要把此端口直接开放到公网。
- Linux 首次部署可在装好 `python3-venv` 的 Debian / Ubuntu 上检查并运行 `deploy/install.sh`，需管理员权限。独立服务账户为 `singroom`，服务目录为 `/opt/singroom`，数据目录为 `/var/lib/singroom`，仅监听 `127.0.0.1:8786`。
- 私网场景可由现场电脑通过 SSH 本地转发连接服务。只绑定可信网卡，限制入站来源，按现场网络填写地址。请事先验证远端主机指纹。
- 自行部署 HTTPS 反向代理时保留 `/ktv/` 前缀和原始 Host，读超时设为 30 秒以上，在服务端启用 `--secure`。健康检查为 `/ktv/healthz`。上线前按所在地要求完成相关手续。
- 升级前使用 SQLite 在线备份或停服备份整个数据目录。替换代码、升级虚拟环境中所需依赖后重启服务，核对健康检查中的版本号。保持单进程运行以同步长轮询通知。

## 开发与验证

```sh
python -m pip install -r requirements.txt pytest playwright==1.58.0
python -m playwright install chromium
python -m pytest -q
python tests/browser.py
python tests/native_ui.py
python tests/ios_ui.py
```

浏览器测试使用临时数据库、独立的手机和大屏会话，以及静默的模拟视频页面。测试不会向 B 站请求音视频。Windows 客户端提供 `SingRoom.exe --selftest http://127.0.0.1:8786/ktv/`，返回 0 表示成功载入点歌台。

## 构建和版本

以 `VERSION` 为准，使用 `v主版本.次版本.修订号` 标签管理版本。仓库只保存源码与构建脚本，发布附件单独放在 GitHub Releases。

在装有 Xcode 的 Mac 上运行 `python3 ios/build.py` 生成未签名的 arm64 真机 IPA。运行 `python3 ios/build.py --simulator` 进行本地 WebKit 大厅和邀请链接测试。显式追加 `--check-server` 可从模拟器验证匿名云端连接，不会发送账号密码。iOS 默认按服务器证书上的域名和指纹验证 IP 直连，独立部署时同时核对 `ios/Cloud.swift` 的证书域名和 `cloud.json` 的配置。

在 Windows 上运行以下命令。Windows 客户端使用系统 .NET Framework 编译器、Inno Setup 6 和指定版本的 WebView2 SDK。构建脚本下载 NuGet 包并核对 SHA-256，安装包包含 WebView2 的许可声明。Android 使用 JDK 17、Android SDK Platform 35 和 Build Tools 35.0.0。

```powershell
python "build.py" windows --iscc "C:/Tools/Inno Setup 6/ISCC.exe"
python "build.py" android --jdk "C:/Tools/jdk-17" --tools "C:/Android/sdk/build-tools/35.0.0" --platform "C:/Android/sdk/platforms/android-35/android.jar"
```

安卓使用 [ZXing Core](https://github.com/zxing/zxing) 3.5.3 离线识别二维码，构建时从 Maven Central 下载并校验 SHA-256，APK 内附 [Apache 2.0 许可](android/Apache-2.0.txt)。iPhone 使用系统 AVFoundation。

两端构建后，`dist/` 中有 EXE、APK 与 `SHA256SUMS.txt`。首次构建 APK 时在 `%LOCALAPPDATA%/SingRoomSigning` 生成本机签名材料，需单独安全备份。更新应用必须沿用原签名，切勿把该目录提交到版本库。

### 发布应用内更新

下载目录为同一 HTTPS 站点的 `/ktv/updates/`，见 `deploy/singroom-api.conf`。客户端按平台读取 `windows.json` 和 `android.json`，使用内置公钥验证清单签名，只接受更高的数字版本号，安装前再次校验大小和 SHA-256。更新请求不携带登录会话。更换服务器证书前须提前规划客户端的指纹迁移。

在有签名材料的发布机上，先更新 `VERSION` 并构建，再用安装了 `cryptography` 的 Python 运行以下命令。仅更新一端时只执行对应平台的命令。

```powershell
python "release.py" windows --notes "填写本次电脑端更新说明"
python "release.py" android --notes "填写本次手机端更新说明"
```

把 `dist/` 中对应平台的版本化安装包发布到服务器 `/var/www/singroom-updates/`，确认下载文件与本地相同后，再原子替换对应的 JSON 清单。GitHub Release 与云端使用同一份安装包。无需重启同唱服务。请勿把整个 dist 目录公开，其中可能有邀请码。

发布私钥和本机口令文件在 `%LOCALAPPDATA%/SingRoomSigning`，须安全备份。仓库中的 `update-key.txt` 只有公钥信息。独立部署自己的发行渠道时，使用独立工作副本和空的签名目录，移开原发行方的公钥文件，再运行 `python "release.py" init`，用新公钥重新构建两个客户端。已有客户端不会信任另一把密钥。

## 相关项目

选型时参考了 [KARALIVE](https://github.com/KARAOKE-MASTER-ZJU/ktv-song-web) 和 [KARAM@S](https://github.com/KARAOKE-MASTER-ZJU/karamas) 的多人点歌及独立大屏思路。本项目独立实现，协议不互通。

[MIT 许可证](LICENSE)
