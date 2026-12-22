# 兼容性与构建来源审查

以下是源码及配方审查结论，不能代替实际编译、PVE 启动、真实代理节点或 DNS API 服务商验证。

## Go 核心与编译器

| 组件 | 锁定配方的版本 | 上游 go.mod 声明 | 选用的官方 Go 宿主工具链 |
| --- | --- | --- | --- |
| Mihomo Meta | 1.19.35 | Go 1.20 | Go 1.26.12 |
| sing-box | 1.14.10 | Go 1.26.0 | Go 1.26.12 |
| Xray-core | 26.11.9 | Go 1.27 | Go 1.27.5，显式 `golang1.27/host` |
| GeoView | 0.2.9 | Go 1.25.0 | Go 1.26.12 |

官方 Go 包框架设置 `GOTOOLCHAIN=local`，不会自动下载更高编译器；因此 Xray 配方必须明确切换宿主依赖，不能只依靠系统 PATH 或修改 go.mod 降低要求。

核对来源：[Mihomo go.mod](https://github.com/MetaCubeX/mihomo/blob/v1.19.35/go.mod)、[sing-box go.mod](https://github.com/SagerNet/sing-box/blob/v1.14.10/go.mod)、[Xray go.mod](https://github.com/XTLS/Xray-core/blob/v26.11.9/go.mod)、[GeoView go.mod](https://github.com/snowie2000/geoview/blob/0.2.9/go.mod)。配方及编译器均来自 `sources.lock.json` 固定的 Git commit；源码下载继续受配方的哈希校验约束。

## ChinaDNS-NG

PassWall feed 原配方复制上游 Release 二进制。本工程改用 `packages/chinadns-ng` 的本地配方，从上游 commit `23af4b1b924fd06c67997fe35840ec7f8064ca31` 编译同一版本 2025.08.09。

Zig 0.10.1 是该上游版本要求的宿主编译器，来自 Zig 官方发行包，固定 SHA256，只用于构建主机。WolfSSL 5.8.2 源码也固定版本、Git commit 记录和 SHA256。启用 DoT、保留 nftset/IPv6，使用 x86_64 基线 CPU，关闭对特定 CPU 汇编扩展的依赖。编译阶段不会再临时下载未校验的 WolfSSL 源码。

`chinadns-preflight.py` 在完整 OpenWrt 构建前独立编译这一组件，并执行其 `--version` 检查。固件中的组件由 OpenWrt 配方再次从相同源码编译，不复制上游发行二进制。仅修改构建版本字符串，使源码归档下的版本号记录正确的 ChinaDNS commit，避免误记录外层 OpenWrt 仓库 commit。

来源：[上游构建说明](https://github.com/zfl9/chinadns-ng/tree/23af4b1b924fd06c67997fe35840ec7f8064ca31)、[Zig 官方发行索引](https://ziglang.org/download/index.json)。精确 URL 和哈希见 `sources.lock.json`。

## Ruby、翻译与防火墙

- OpenClash 所需 Ruby 和 Ruby YAML 保留；关闭可选 YJIT，不为 YAML 解析引入整套 Rust/LLVM 宿主编译。
- PassWall2 的旧中文翻译目录转为官方 LuCI 识别的 zh_Hans/zh_Hant；安装语言包名仍为 zh-cn/zh-tw。
- HomeProxy 按独立 package 仓库接入，不让 feed 扫描器直接扫描其根 Makefile。
- 使用 firewall4/nftables、dnsmasq-full nftset、nft-tproxy、nft-socket 和 TUN；PassWall2 的 iptables 透明代理选项关闭。
- 四款代理服务默认关闭。配置校验、manifest 校验及关闭状态下的 `fw4 check` 不代表四款服务同时运行兼容，也不代表各协议和真实节点已实测。

## 测试边界

当前真实结果以 Actions、Release 和 `VERSION.md` 为准。没有实际 PVE VM 启动记录前，始终标为「PVE 未验证」。即便 QEMU BIOS/UEFI 冒烟测试通过，也只证明隔离 QEMU 环境下的启动及脚本检查通过。

## 实际启动日志中的 fw4 提示

2026-12-22 BIOS/UEFI 均通过 `fw4 check`，日志结尾为 `Ruleset passes nftables check.`。同时保留上游配置提示：PassWall2 的 `reload` 选项不受 fw4 支持；四款插件关闭时，其运行时生成的 include 文件尚不存在，fw4 提示忽略相应段。这些提示没有导致本次规则集检查失败，不能据此宣称启用后的透明代理规则已通过验证。完整原始日志随 Release 提供。
