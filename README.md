# OpenWrt PVE x86_64 定制固件

已交付：[OpenWrt 25.12.7 固件与校验文件](https://github.com/grayidea/openwrt/releases/tag/openwrt-25.12.7-50941260862-verified-50953681729-1)。源码编译成功，QEMU BIOS/UEFI 启动检查通过；实际 PVE VM 尚未验证。详细证据见 [构建记录](docs/BUILD-HISTORY.md)。

目标：官方 OpenWrt 25.12.7、ext4、2048 MiB 根分区、64 MiB 启动/内核分区，分别生成 Legacy BIOS 和 UEFI 镜像。版本与全部 feed 固定在 `sources.lock.json` 中，编译不会自动跟随分支更新。

## 当前验证状态

工程已创建。实际 Actions 编译结果以本仓库 Actions 的成功记录、对应 Release 和 SHA256SUMS 为准；创建工程、语法检查通过均不代表编译成功。QEMU 冒烟测试通过也不代表已经在 PVE 启动验证。尚未执行真实 PVE VM 启动验证。

## 默认设置

| 项目 | 设置 |
| --- | --- |
| LAN | eth0 / br-lan，192.168.1.2/24 |
| 默认网关、DNS | 192.168.1.1 |
| DHCPv4、DHCPv6、RA 服务 | 关闭，保留 dnsmasq DNS 功能 |
| IPv6 | 保留内核、协议栈和 DHCPv6 客户端；lan6 在 LAN 上申请地址，不申请前缀、不发送 RA |
| LuCI | 官方界面、Bootstrap、简体中文、HTTP/HTTPS |
| Nikki / OpenClash / HomeProxy / PassWall2 | 配置关闭，启动项禁用 |
| 密码、SSH 授权公钥、订阅、DNS API 凭据 | 不预置 |
| 定时重启 | 使用官方 LuCI「系统 → 计划任务」，默认不安排重启 |
| ACME | acme.sh、完整 DNS API、官方 LuCI 配置界面、每日自动续期机制 |

IPv6 地址与默认路由仍依赖主路由提供的 RA / DHCPv6；本固件不会自动把 LAN 客户端的 IPv6 流量引到旁路由。额外网卡不配置为 WAN，PVE 必须把第一张网卡接入主路由所在网桥。首次进入管理界面后自行设置 root 密码；HTTPS 自签名证书/设备 SSH host key 由设备运行时生成，不在仓库或交付镜像中预置个人密钥。

## 插件与依赖策略

| 组件 | 可信上游 | 集成方式 |
| --- | --- | --- |
| OpenWrt / LuCI / 基础软件 | openwrt 组织 | 官方稳定版及该版本固定的 packages/luci/routing feed |
| Nikki | nikkinikki-org/OpenWrt-nikki | 固定 commit；mihomo-meta 1.19.35，由源码构建 |
| OpenClash | vernesong/OpenClash | 固定 commit；`/etc/openclash/core/clash_meta` 指向本机 `/usr/libexec/mihomo` |
| HomeProxy | immortalwrt/homeproxy | 固定 commit；作为独立 package 放入源码树，使用共享 sing-box |
| PassWall2 | Openwrt-Passwall/openwrt-passwall2 | 固定 commit；nftables 模式，Xray 与 sing-box |
| PassWall 核心软件 | Openwrt-Passwall/openwrt-passwall-packages | 只覆盖 sing-box、xray-core、geoview、tcping、v2ray-geodata 配方 |

全部 Git commit 见 `sources.lock.json`；上游配方继续固定核心版本及下载哈希。不要把固定 tag 更新当作自动更新策略。更新时必须审查 commit 和下载哈希，并重新编译、运行测试。

Nikki 上游要求 OpenWrt ≥24.10、Linux ≥5.13、firewall4，满足本工程选型。OpenClash 和 PassWall2 均有 nftables 模式；HomeProxy 使用 firewall4 + nft-tproxy。`dnsmasq-full` 替代 `dnsmasq`，共享的 sing-box 和 Mihomo 各只安装一个版本，禁用 PassWall2 iptables 透明代理选项，不引入 legacy 防火墙。VirtIO 网卡、块设备和 SCSI 驱动由官方 x86_64 内核内建，无需请求不存在的 kmod-virtio 软件包。

Xray 26.11.9 的 `go.mod` 要求 Go 1.27，构建脚本将该配方的宿主依赖明确指定为同一官方锁定 feed 内的 `golang1.27/host`（1.27.5）；其他核心继续使用默认 Go 1.26.12，不修改核心源码或降低其 Go 版本要求。

构建脚本显式将 PassWall2 的旧中文翻译目录名 `zh-cn/zh-tw` 转为官方 LuCI 识别的 `zh_Hans/zh_Hant`，产出的语言包名称保持不变。覆盖共享内核配方前先卸载旧 feed 链接，避免 `feeds install -f` 未替换已有 feed 包。

ChinaDNS-NG 不采用 PassWall feed 的预编译二进制配方，而是从上游 `23af4b1b924fd06c67997fe35840ec7f8064ca31` 编译，保留 DoT、IPv6 和 nftset 支持。其固定 WolfSSL 源码及主机 Zig 编译器均校验 SHA256，Zig 只作为构建主机工具，不进入固件。CI 在完整构建前先编译并运行这一组件的版本检查。Ruby 保留，但关闭可选 YJIT，避免为 YAML 解析功能引入整套 Rust/LLVM 构建。

这些是源码依赖审查结论，不等同于所有协议、节点、DNS 服务商均已实测兼容。最终由 `make defconfig` 严格检查每项请求、固件打包的文件冲突检查、最终 manifest 检查、双启动模式 QEMU 测试逐步确认。四款代理只能择一启用；同时运行会争用 DNS、策略路由、端口和 nftables 规则。要切换插件，先停用当前插件并确认其规则清理完成，再启用另一个。

## 自动编译与发布

将工程推送至本仓库 `main` 会自动触发，亦可在 Actions → Build OpenWrt PVE → Run workflow 手动运行。需要仓库启用 GitHub Actions；工作流使用仓库自带 `GITHUB_TOKEN` 发布 Release，无需添加个人令牌或密钥到代码。

流程：安装 Ubuntu 24.04 构建依赖 → 按 commit 拉取源码 → 显式选择 feed 覆盖 → `make defconfig` 和请求校验 → 下载源码 → 编译 → 核对镜像/manifest → QEMU BIOS/UEFI 启动和默认配置检查 → 上传 artifact → 创建唯一 Release。

并行编译失败会自动用 `-j1 V=s` 诊断重试一次。任何阶段失败都不发布 Release，并通过 `always()` 保存准备日志、下载日志、编译日志和 `.config`。不要用关闭检查、忽略错误、移除所需插件来伪造成功。CI 根据内存选择两至四线程，12 GiB 以下保持两线程；完整构建可能需要数小时。缓存保存源码下载、宿主工具、交叉编译器及 Go 构建缓存，失败后也会尝试保存，缓存保存失败不会掩盖编译结果。镜像生成后即使 QEMU 检查失败也保留诊断 artifact，但仅全部验证通过才发布 Release。

源码构建默认镜像文件名不带版本号；收集器兼容原生命名和官方发行命名，仅把交付文件名规范为带版本号的形式，不修改镜像字节。来源 commit、可用的 profiles 版本和 QEMU 中的实际系统版本均需匹配锁文件。若收集失败，原始镜像另存诊断 artifact，仍不发布 Release。

每次 Release 包括：

- `*-ext4-combined.img.gz`：Legacy BIOS。
- `*-ext4-combined-efi.img.gz`：UEFI，PVE 使用 OVMF 并关闭 Secure Boot。
- `SHA256SUMS`：全部交付文件的 SHA256。
- `*.manifest`：固件实际安装的软件包及版本。
- `sources.lock.json`、`build.config`、官方 buildinfo：来源和构建配置记录。
- `VERSION.md`：工程版本、构建状态、启动验证边界。
- `qemu-bios.log`、`qemu-uefi.log`：独立隔离的 QEMU 冒烟测试证据。

测试实际解压镜像并核对磁盘分区大小，以 VirtIO 磁盘/网卡启动，检查 LAN/DHCP/插件配置、三个核心可执行、root 无预设密码、无代理进程和 `fw4 check`。不测试真实代理节点、证书申请或 PVE 硬件配置。网络测试使用 QEMU user 网络，不连接家庭 LAN。

## 本地 Linux 构建

请使用与 Actions 相同依赖的 Ubuntu 24.04 x86_64 环境，至少预留约 40 GB 可用磁盘，建议 8 GB 以上内存。不要在 macOS 原生环境直接执行完整构建。

```sh
bash scripts/build.sh
python3 scripts/smoke.py
(cd dist && sha256sum -c SHA256SUMS)
```

构建目录和下载文件不进 Git。`scripts/prepare.py` 可复用已拉取的固定 revision，但更改锁文件或配方后建议清理 `build/` 完整重建，避免陈旧输出。

## PVE 安装及验证

下载对应 Release，先校验 SHA256，再解压镜像。创建新 VM，建议 2 vCPU、2 GB 内存，第一张网卡设为 VirtIO 并连接现有 LAN 网桥。不要直接覆盖现用路由器磁盘。

```sh
sha256sum -c SHA256SUMS
# 示例 VMID 和存储名称，务必按实际环境替换：
gunzip -k openwrt-25.12.7-x86-64-generic-ext4-combined-efi.img.gz
qm importdisk 102 openwrt-25.12.7-x86-64-generic-ext4-combined-efi.img local-lvm
```

在 PVE 界面把导入的「未使用磁盘」挂载为 VirtIO 或 SCSI，设置为第一启动项。UEFI 选择 OVMF，添加 EFI Disk，取消预注册密钥/Secure Boot；Legacy 镜像选择 SeaBIOS。磁盘建议分配 3 GB 以上；扩大虚拟磁盘不会自动扩大本工程固定的 2048 MiB 根分区。

启动前确认 192.168.1.2 无冲突。首次测试先在 PVE 控制台查看 `ip addr`、`ip route`、`ip -6 route`、`uci show dhcp`、`fw4 check`；从同网段访问 `http://192.168.1.2` 并设置密码。验证 DHCP/RA 不向现有网络发放地址。各插件保持关闭，再逐一配置测试。只有完成真实 PVE VM 启动与网络验证后，才能标为「PVE 启动验证成功」。

## ACME 与定时重启

在「服务 → ACME」填入自己的邮箱、域名、DNS API 类型和权限最小化的凭据，再启用证书配置。默认移除上游带的示例 DNS API 账号及密码。ACME 服务负责建立每日续期任务；没有启用的证书配置时不会申请证书。证书申请需要可用 DNS、外网连接、正确时间和对应域名权限，不保证每个 DNS API 均已实测。申请成功后按需求在 LuCI/uhttpd 中配置证书路径和重载动作。

「系统 → 计划任务」可增加 `30 4 * * * /sbin/reboot`（每日北京时间 04:30）。默认仅提供注释示例 `/etc/openwrt-custom/reboot.cron.example`，不自动重启。未加入第三方主题、远程管理代理或其他无关服务。

## 复用已编译镜像验证

若编译和镜像校验已成功，仅启动测试脚本出现错误，可运行 Actions 的 `Verify and release existing firmware`，输入原构建 run ID。该流程核验原始 artifact 的 SHA256、源码 commit、锁文件和配置，重新启动 BIOS/UEFI 镜像，确认镜像字节未改变后发布。Release 保留原固件 commit，另记验证脚本 commit；不会重新编译，也不会跳过启动测试。测试脚本修复提交使用 `[skip ci]` 避免触发完整构建，独立验证流程通过手动触发执行。
