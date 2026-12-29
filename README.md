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

- 只有一个发布入口：[Publish LUNE for LazyCat](https://github.com/lazycat-contrib/lune-lzcapp/actions/workflows/lazycat.yml)。每小时第 23 分钟（UTC）自动运行。手动发布时选择 `main`，点击 **Run workflow** 即可；勾选 `dry-run` 只预览，不写入仓库、创建 Release 或投递商店。
- `lazycat-github-action@v1` 直接从 `ghcr.io/ca-x/lune` 选择最新的 `X.Y.Z` 稳定版，忽略构建标签和预发布版，禁止降级。它将 `linux/amd64` 镜像复制到懒猫镜像仓库，更新 `package.yml` 和 `lzc-manifest.yml`，构建 LPK 并创建 `v<版本>` 标签及 GitHub Release。无需事先打标签。更新说明取自 `ca-x/lune-web` 对应版本。
- `lune-kvrocks` 不参与自动升级。升级时同时更新 `cache/Dockerfile` 的版本与 amd64 摘要，以及 `lzc-manifest.yml` 中对应的懒猫镜像地址，随下一版月白发布。
- GitHub Release 附件名为 `community.lazycat.app.lune-v<版本>.lpk`。保留最近 10 个已发布版本，并保护当前和 Latest Release。喵喵商店使用公开下载地址和 SHA256，工作流核对回执、公开目录和包体积。
- 同一工作流中的官方投递任务下载并校验同一份 LPK。已有待审版本时只延后官方投递，不影响喵喵；后续运行按最新 Release、公开版本和 SHA256 回执判断是否需要补投，不重复送审。镜像复制和官方投递使用 `LZC_API_TOKEN`，喵喵使用 `APPSTORE_URL` 和 `APPSTORE_TOKEN`。
- `application.oidc_redirect_path` 让微服注册 `/api/auth/oidc/callback/lazycat`。服务从平台环境读取 issuer URI、client ID 和 secret，使用 `SITE_BASE=https://{{ .S.AppDomain }}` 构造回调。初始化要求经过 OAuth 校验的 `ADMIN` 组身份，恢复开关默认关闭。 [懒猫 OIDC](https://developer.lazycat.cloud/advanced-oidc.html) · [平台部署变量](https://developer.lazycat.cloud/advanced-envs.html)

[发布工作流](.github/workflows/lazycat.yml) · [打包与喵喵配置](.github/lazycat-action.yml) · [官方商店配置](.github/lazycat-official.yml)

## [月白客户端](https://ca-x.github.io/lune-web/#clients)

从月白服务端 0.5.14 起，站长可在「站点管理 → 客户端」开启局域网发现，填写微服在家庭网络中的 IPv4 地址并保存。例如微服是 `192.168.1.20`，就填这个地址，不填容器 IP 或懒猫域名。建议在路由器上固定微服地址。旧版客户端使用月白本地密码。服务端 0.5.19 起，原生客户端需专业版或旗舰版，使用配对码连接。

在懒猫局域网转发工具里选择月白，添加 UDP 39371 到 UDP 39371 用于发现、TCP 39372 到 TCP 39372 用于访问。四层入口本身不保证物理局域网可达。客户端会主动查找，选择站点后登录。外部端口不同时在客户端「自定义端口」分别填写两个外部端口。跨网段或无法发现时可直接输入 `http://192.168.1.20:39372`。此入口采用 HTTP，请仅在可信局域网开放，不做公网映射。关闭选项可停止接受新连接，原 HTTPS 服务不受影响。

### 公网域名与自定义端口

以 `https://tv.example.com:8443` 为例。公网访问走月白的 **Web 入口**，不需要开启局域网发现。不要把 UDP 39371 或 TCP 39372 映射到公网：前者只用于发现，后者是限制私网 IP 和 Host 的明文 HTTP 入口，不能作为域名反代的上游。

1. 将 `tv.example.com` 的 A 记录指向路由器的公网 IPv4，动态地址使用 DDNS。若运营商使用 CGNAT 且没有可入站的公网地址，单靠端口转发无效，可改用 VPN 或 HTTPS 隧道。
2. 在路由器添加一条规则：**外部 TCP 8443 → 反向代理主机 192.168.1.10 的 TCP 8443**（替换为实际地址）。代理监听 8443，配置该域名的可信 TLS 证书；仅开放此端口时可用 DNS-01 签发。使用标准 HTTPS 端口时改用 443，访问地址可省略端口。
3. 在懒猫侧使用支持自定义域名的应用网关，将该域名绑定到**月白应用**，不要转发整个微服管理入口。当前安装包只通过应用网关提供 Web 服务，`lune:3000` 是应用内部地址，不能直接把路由器指向 `微服IP:3000`。网关须支持 WebSocket、Range，并保留外部域名、端口和 HTTPS 协议。若网关只识别原始应用域名，单做 NAT 或 CNAME 不会完成域名绑定；此时优先通过懒猫网络访问原应用地址，或使用独立 Docker 部署。当前包的 `SITE_BASE` 指向懒猫应用域名，懒猫登录回调仍需能访问原域名。
4. 若授权绑定了域名，先确认包含 `tv.example.com`。手机关闭 Wi-Fi，用蜂窝网络访问 `https://tv.example.com:8443/api/client/info`，应返回月白站点 JSON，而不是登录页或跳转。核对 `serverId` 与内网一致后，在原生客户端「站点 → 地址」为已有站点添加 `https://tv.example.com:8443`，不带 API 路径，无需重复配对。可自动选址，也可手动固定公网地址。
