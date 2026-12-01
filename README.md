# 月白

月白把自己的影视源、M3U 直播订阅和 Emby 片库放在一个站点。家庭成员可以在手机、平板和电脑上使用各自的账号收藏影片、选集和续播。[上游项目](https://github.com/ca-x/lune)

![月白桌面端片库](screenshots/desktop-library.png)

## 首次使用

在喵喵商店搜索「月白」安装。包 ID 为 `community.lazycat.app.lune`。[喵喵商店版本信息](https://apps.pushcat.eu.org/api/v1/packages/community.lazycat.app.lune/latest-version)

1. 安装时记下站长用户名和安装向导生成的随机密码。打开月白后输入这组凭据。
2. 在账户菜单中进入「站点管理 → 站点配置」。可以添加苹果 CMS 接口或 M3U 地址，也可以从订阅导入影视源。保存后回到片库浏览和搜索。
3. 家庭成员从登录页注册自己的账号，或按站长设置使用邀请码。成功登录后，懒猫会按当前微服用户记住这次凭据。会话到期后点「登录」即可继续。主动退出或在月白内改密会清除已记住的凭据。

## 存储与备份

SQLite 数据库位于容器 `/app/data/lune.sqlite3`。`/app/data` 绑定到微服的 `/lzcapp/var`，账号、配置和观看记录随此目录持久保存。站长可在「备份与恢复」输入独立的备份密码，导出加密快照。恢复会替换现有数据。文件选择器支持本机或懒猫网盘。

![月白在手机与平板上播放摄影短片](screenshots/mobile-player.png)

截图使用本地演示片库，影像取自 [NASA Image and Video Library](https://images.nasa.gov/)。安装后由站长配置自己的片源。

## 维护与发布

- 目标为 `linux/amd64`，微服系统最低版本为 1.6.0，以 `65532:65532` 运行服务并映射持久目录属主。
- 发布前须由负责人确认前端、DDIA 与 Rust 复审通过，并提供已发布的上游版本及 SHA256 摘要。核对 GHCR 后，将 `runtime/Dockerfile` 固定为该版本及摘要，更新 `package.yml`，再推送对应版本标签。工作流只接受与包版本相同的 `v<版本>` 标签和固定摘要的镜像引用。
- 月白只发布到喵喵商店。Actions 将对应平台镜像内嵌到 LPK v2，把 `<包 ID>-v<版本>.lpk` 上传到 GitHub Release，再向喵喵提交下载地址和 SHA256。若该版本已在喵喵上架，工作流跳过重复提交。历史 Release 及其资产会保留，供喵喵下载旧版本。
- 工作流重新下载 Release 资产并计算 SHA256，再核对喵喵回执和公开目录中的包 ID、版本、下载地址及摘要。发布仅使用喵喵的 `APPSTORE_URL` 和 `APPSTORE_TOKEN` 两项组织 Actions Secrets。

[发布配置](.github/lazycat-action.yml) · [GitHub Actions 工作流](.github/workflows/lazycat.yml)
