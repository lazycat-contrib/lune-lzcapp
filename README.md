# 月白

月白把自己的影视源、M3U 直播订阅和 Emby 片库放在一个站点。家庭成员可以在手机、平板和电脑上使用各自的账号收藏影片、选集和续播。[上游项目](https://github.com/ca-x/lune)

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
- 上游完成验收并公开 GitHub 正式版后，`sync-upstream.yml` 每小时检查一次。它核对上游校验和文件、发行包摘要和 GHCR 双架构镜像摘要，更新 `package.yml` 与 `runtime/Dockerfile`，推送匹配的 `v<版本>` 标签并启动打包。需要立即同步时，可从默认分支运行 **Sync published LUNE releases**。同步使用仓库自带的 GitHub Actions 权限。
- 单独升级 Kvrocks 时，可更新 `cache/Dockerfile` 的版本和 linux/amd64 镜像摘要，再递增 `package.yml` 的版本并推送匹配标签。该包沿用已经固定的 LUNE 运行镜像。
- 获准推送新版本标签后，Actions 将 amd64 镜像内嵌到 LPK v2，把版本化 LPK 上传到 GitHub Release。喵喵商店接收该资产的公开地址和 SHA256，单独校验社区回执与公开目录。官方流程只读查询本包审核状态，有任何待审版本即保留原单并延后投递；无待审时下载并验证同一 Release 资产，上传前再次检查审核状态。历史 Release 和下载地址继续保留。
- 两店分别核对包 ID、版本与 SHA256，喵喵另核对目录下载地址；官方投递后回读审核状态。审核查询可单独运行 `official-review.yml`。`official-release.yml` 每三小时的第 17 分钟（UTC）自动核对下游 latest、官方待审单、官方上架版本和发布提交上的 SHA256 回执。旧单清空后自动续送同一份 LPK。上传前用开发者凭据按准确包名查询建档状态。平台明确返回缺失时，使用默认分支维护的应用资料、两张桌面和三张手机截图申请建档；已有记录直接提交版本。查到本版在审、已有已送回执或公开目录版本相同或更新时，本轮结束。任务摘要区分待提交、已送审和已上架，也可在默认分支立即手动复核。社区任务使用 `APPSTORE_URL` 和 `APPSTORE_TOKEN`，官方任务使用 `LZC_API_TOKEN`。
- `application.oidc_redirect_path` 让微服注册 `/api/auth/oidc/callback/lazycat`。服务从平台环境读取 issuer URI、client ID 和 secret，使用 `SITE_BASE=https://{{ .S.AppDomain }}` 构造回调。初始化要求经过 OAuth 校验的 `ADMIN` 组身份，恢复开关默认关闭。 [懒猫 OIDC](https://developer.lazycat.cloud/advanced-oidc.html) · [平台部署变量](https://developer.lazycat.cloud/advanced-envs.html)

[发布配置](.github/lazycat-action.yml) · [上游同步](.github/workflows/sync-upstream.yml) · [懒猫打包](.github/workflows/lazycat.yml)
