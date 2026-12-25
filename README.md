# 月白

月白把自己的影视源、M3U 直播订阅和 Emby 片库放在一个站点。家庭成员可以在手机、平板和电脑上使用各自的账号收藏影片、选集和续播。[上游项目](https://ca-x.github.io/lune-web/)

![月白桌面端片库](screenshots/desktop-library.png)

## 首次使用

包 ID 为 `community.lazycat.app.lune`。支持懒猫 OIDC 登录，从 0.1.0 升级会沿用原有账号和片库。[喵喵商店版本信息](https://apps.pushcat.eu.org/api/v1/packages/community.lazycat.app.lune/latest-version)

1. 五个部署参数均为可选，懒猫会跳过安装向导。安装后打开月白，由微服管理员通过懒猫 OIDC 初始化站点。站长可以现在设置本地密码，也可选择「稍后设置」继续使用懒猫登录。月白会提醒站长，直到补设密码。[懒猫部署参数规范](https://developer.lazycat.cloud/spec/deploy-params.html)
2. 升级后沿用数据库中已有的站长与本地密码。后续新用户遵循站点的注册和邀请码设置。收藏和观看记录归各自账号所有。
3. 日常维护时可调整应用的部署参数。忘记本地密码时，填入当前登录名和新密码后临时开启「恢复已有账号密码」，启动成功后关闭此开关并清除临时密码。通过 `/login?method=local` 登录后，进入「个人资料 → 账号设置 → 外部登录」即可管理绑定，站长的绑定权限由部署参数控制。

| 部署参数 | 环境变量 | 默认值 |
| --- | --- | --- |
| 站长用户名 | `USERNAME` | 留空 |
| 站长密码 | `PASSWORD` | 留空 |
| 使用懒猫登录初始化 | `LUNE_OIDC_ALLOW_SETUP` | 开启 |
| 允许站长绑定懒猫登录 | `LUNE_OIDC_ALLOW_OWNER_BINDING` | 开启 |
| 恢复已有账号密码 | `LUNE_RESET_PASSWORD` | 关闭 |

## 存储与备份

SQLite 数据库位于容器 `/app/data/lune.sqlite3`。`/app/data` 绑定到微服的 `/lzcapp/var`，账号、配置和观看记录随此目录持久保存。应用内网的 `lune-kvrocks:6666` 使用固定 amd64 摘要的 Apache Kvrocks 2.17.0，为片库、搜索、直播和节目单提供缓存。RocksDB 独立位于 `/lzcapp/var/kvrocks`，以 `999:999` 运行，微服自动生成连接凭据。升级沿用 SQLite 原路径；缓存未就绪时月白可启动并回源。

站长可在「备份与恢复」输入独立的备份密码，导出加密快照。恢复会替换现有数据。文件选择器支持本机或懒猫网盘。

![月白在手机与平板上播放摄影短片](screenshots/mobile-player.png)

截图使用本地演示片库，影像取自 [NASA Image and Video Library](https://images.nasa.gov/)。安装后由站长配置自己的片源。

## 维护与发布

- 目标为 `linux/amd64`，微服系统最低版本为 1.6.0，以 `65532:65532` 运行服务并映射持久目录属主。
- 上游完成验收并公开 GitHub 正式版后，`sync-upstream.yml` 每小时检查一次。它核对校验和文件、发行包摘要与 GHCR 双架构镜像摘要，再通过 `LZC_API_TOKEN` 将固定摘要的 LUNE 和 Kvrocks 镜像复制到懒猫镜像仓库。复制成功后，更新 `package.yml`、`runtime/Dockerfile` 与 `lzc-manifest.yml`，推送匹配的 `v<版本>` 标签并启动打包。需要立即同步时，可从默认分支运行 **Sync published LUNE releases**。
- 单独升级 Kvrocks 时，更新 `cache/Dockerfile` 的版本和 linux/amd64 镜像摘要，将该镜像复制到懒猫镜像仓库并更新 `lzc-manifest.yml` 中的 `lune-kvrocks` 镜像地址。递增 `package.yml` 的版本后推送匹配标签。
- LPK v2 引用 `registry.lazycat.cloud` 上的镜像。GitHub Release 提供带版本号的 LPK，发布流程保留最近 10 个已发布的 Release，并保护当前发布和 GitHub 标记的 Latest Release。喵喵商店接收 LPK 的公开地址和 SHA256，工作流核对社区回执、公开目录和包体积。官方工作流下载并验证同一份 LPK，在上传前检查审核状态，有待审版本时延后投递。
- 两店分别核对包 ID、版本与 SHA256，喵喵另核对目录下载地址；官方投递后回读审核状态。审核查询可单独运行 `official-review.yml`。`official-release.yml` 每三小时的第 17 分钟（UTC）自动核对下游 latest、官方待审单、官方上架版本和发布提交上的 SHA256 回执。旧单清空后自动续送同一份 LPK。上传前用开发者凭据按准确包名查询建档状态。平台明确返回缺失时，使用默认分支维护的应用资料、两张桌面和三张手机截图申请建档；已有记录直接提交版本。查到本版在审、已有已送回执或公开目录版本相同或更新时，本轮结束。任务摘要区分待提交、已送审和已上架，也可在默认分支立即手动复核。社区任务使用 `APPSTORE_URL` 和 `APPSTORE_TOKEN`，官方任务使用 `LZC_API_TOKEN`。
- `application.oidc_redirect_path` 让微服注册 `/api/auth/oidc/callback/lazycat`。服务从平台环境读取 issuer URI、client ID 和 secret，使用 `SITE_BASE=https://{{ .S.AppDomain }}` 构造回调。初始化要求经过 OAuth 校验的 `ADMIN` 组身份，恢复开关默认关闭。 [懒猫 OIDC](https://developer.lazycat.cloud/advanced-oidc.html) · [平台部署变量](https://developer.lazycat.cloud/advanced-envs.html)

[发布配置](.github/lazycat-action.yml) · [上游同步](.github/workflows/sync-upstream.yml) · [懒猫打包](.github/workflows/lazycat.yml)

## [月白客户端](https://ca-x.github.io/lune-web/#clients)

从月白服务端 0.5.14 起，站长可在「站点管理 → 客户端」开启局域网发现，填写微服在家庭网络中的 IPv4 地址并保存。例如微服是 `192.168.1.20`，就填这个地址，不填容器 IP 或懒猫域名。建议在路由器上固定微服地址。旧版客户端使用月白本地密码。服务端 0.5.19 起，原生客户端需专业版或旗舰版，使用配对码连接。

在懒猫局域网转发工具里选择月白，添加 UDP 39371 到 UDP 39371 用于发现、TCP 39372 到 TCP 39372 用于访问。四层入口本身不保证物理局域网可达。客户端会主动查找，选择站点后登录。外部端口不同时在客户端「自定义端口」分别填写两个外部端口。跨网段或无法发现时可直接输入 `http://192.168.1.20:39372`。此入口采用 HTTP，请仅在可信局域网开放，不做公网映射。关闭选项可停止接受新连接，原 HTTPS 服务不受影响。

### 公网域名与自定义端口

以 `https://tv.example.com:8443` 为例。公网访问走月白的 **Web 入口**，不需要开启局域网发现。不要把 UDP 39371 或 TCP 39372 映射到公网：前者只用于发现，后者是限制私网 IP 和 Host 的明文 HTTP 入口，不能作为域名反代的上游。

1. 将 `tv.example.com` 的 A 记录指向路由器的公网 IPv4，动态地址使用 DDNS。若运营商使用 CGNAT 且没有可入站的公网地址，单靠端口转发无效，可改用 VPN 或 HTTPS 隧道。
2. 在路由器添加一条规则：**外部 TCP 8443 → 反向代理主机 192.168.1.10 的 TCP 8443**（替换为实际地址）。代理监听 8443，配置该域名的可信 TLS 证书；仅开放此端口时可用 DNS-01 签发。使用标准 HTTPS 端口时改用 443，访问地址可省略端口。
3. 在懒猫侧使用支持自定义域名的应用网关，将该域名绑定到**月白应用**，不要转发整个微服管理入口。当前安装包只通过应用网关提供 Web 服务，`lune:3000` 是应用内部地址，不能直接把路由器指向 `微服IP:3000`。网关须支持 WebSocket、Range，并保留外部域名、端口和 HTTPS 协议。若网关只识别原始应用域名，单做 NAT 或 CNAME 不会完成域名绑定；此时优先通过懒猫网络访问原应用地址，或使用独立 Docker 部署。当前包的 `SITE_BASE` 指向懒猫应用域名，懒猫登录回调仍需能访问原域名。
4. 若授权绑定了域名，先确认包含 `tv.example.com`。手机关闭 Wi-Fi，用蜂窝网络访问 `https://tv.example.com:8443/api/client/info`，应返回月白站点 JSON，而不是登录页或跳转。核对 `serverId` 与内网一致后，在原生客户端「站点 → 地址」为已有站点添加 `https://tv.example.com:8443`，不带 API 路径，无需重复配对。可自动选址，也可手动固定公网地址。
