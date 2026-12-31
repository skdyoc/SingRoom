# 同唱 SingRoom

现场聚会用的自托管点歌台。电脑接电视或投影，一台设备打开大屏，其余人用手机点歌。每个人都有独立账号，**同一个房间里所有人权限相同**。任何人都可以控制播放、调整顺序或移除任意待唱歌曲。

[下载 Windows 安装包、Android APK 及校验值](https://github.com/skdyoc/SingRoom/releases/latest) · [版本记录](CHANGELOG.md)

## 开始唱

1. 启动自己的服务，将可信的点歌台地址和邀请码分别告诉朋友。安装包中不含公共服务器、通用账号或密钥。
2. 电脑打开 Windows 客户端，填入手机能访问的地址，例如 `http://192.168.1.20:8786/ktv/`。注册同唱账号并创建房间，点「大屏模式」。如果用本机回环地址连接，生成的二维码只能在本机使用。
3. 手机相机扫大屏二维码，用浏览器登录即可，也可在 Android 客户端填服务地址、登录并输入 6 位房间号。二维码只带房间号，不含邀请码。
4. 输入歌名、歌手、BV 号或 B 站分享链接。点「选版本」选择分 P，可填写同一视频的伴奏分 P 序号，或另一条伴奏视频完整链接。若搜索不可用，选择「手动点歌」填写标题及 BV 号。
5. 按点歌顺序播放。大家都能置顶、上移、下移、移除、切歌、重唱、暂停、继续、调音量或前后跳 10 秒。点歌人显示在歌曲下方。每个账号可收藏、再点，房间保留最近 50 首已唱记录。

## 支持范围

| 终端 | 用途 |
|---|---|
| Windows 10/11 x64，安装 WebView2 Runtime | 点歌及大屏。播放器页面提供可控制的视频元素时，支持播完切歌、暂停、继续、音量和快进快退。首次有声播放可能需要手动点击。 |
| Android 8+，系统 WebView | 点歌和遥控。首次使用需手填地址。APK 使用项目证书签名。 |
| 移动或桌面浏览器 | 免安装控制端。大屏使用官方外链播放器，受跨域限制，需手动切歌，音量和暂停请直接操作播放器。 |

使用 [B 站外链播放器](https://player.bilibili.com/)。服务器只读取公开元数据并保存歌单，不收集 B 站账号密码，不下载、转换或转发音视频。搜索和短链接解析依赖第三方服务，可能受网络、限流和接口变化影响。部分视频不支持站外播放。仅使用有权使用的内容。

原唱与伴奏需各自选择版本，切换会从头播放。字幕取决于视频本身。当前不提供 AI 消音、独立歌词同步、麦克风混响、升降调或打分。Windows 安装包没有 Authenticode 签名，下载后请核对 SHA-256。

## 服务端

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
python -m pip install -r requirements.txt pytest playwright
python -m playwright install chromium
python -m pytest -q
python tests/browser.py
```

浏览器测试使用临时数据库、独立的手机和大屏会话，以及静默的模拟视频页面。测试不会向 B 站请求音视频。Windows 客户端提供 `SingRoom.exe --selftest http://127.0.0.1:8786/ktv/`，返回 0 表示成功载入点歌台。

## 构建和版本

以 `VERSION` 为准，使用 `v主版本.次版本.修订号` 标签管理版本。仓库只保存源码与构建脚本，发布附件单独放在 GitHub Releases。

在 Windows 上运行以下命令。Windows 客户端使用系统 .NET Framework 编译器、Inno Setup 6 和指定版本的 WebView2 SDK。构建脚本下载 NuGet 包并核对 SHA-256，安装包包含 WebView2 的许可声明。Android 使用 JDK 17、Android SDK Platform 35 和 Build Tools 35.0.0。

```powershell
python "build.py" windows --iscc "C:/Tools/Inno Setup 6/ISCC.exe"
python "build.py" android --jdk "C:/Tools/jdk-17" --tools "C:/Android/sdk/build-tools/35.0.0" --platform "C:/Android/sdk/platforms/android-35/android.jar"
```

两端构建后，`dist/` 中有 EXE、APK 与 `SHA256SUMS.txt`。首次构建 APK 时在 `%LOCALAPPDATA%/SingRoomSigning` 生成本机签名材料，需单独安全备份。更新应用必须沿用原签名，切勿把该目录提交到版本库。

## 相关项目

选型时参考了 [KARALIVE](https://github.com/KARAOKE-MASTER-ZJU/ktv-song-web) 和 [KARAM@S](https://github.com/KARAOKE-MASTER-ZJU/karamas) 的多人点歌及独立大屏思路。本项目独立实现，协议不互通。

[MIT 许可证](LICENSE)
