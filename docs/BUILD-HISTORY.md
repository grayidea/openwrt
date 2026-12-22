# 实际构建记录

日期：2026-12-21 至 2026-12-22（北京时间）。下表记录真实 GitHub Actions 运行，不能将源码提交或语法检查等同于固件编译成功。

| 运行 | 状态 | 原因 / 处理 |
| --- | --- | --- |
| [50825651358](https://github.com/grayidea/openwrt/actions/runs/50825651358) | 主动取消 | 在长时间编译前修正共享核心 feed 覆盖语义和 PassWall2 中文翻译目录兼容性。 |
| [50826253994](https://github.com/grayidea/openwrt/actions/runs/50826253994) | 失败 | HomeProxy 是独立软件包仓库，直接作为 feed 根目录时扫描产生 `target pattern contains no '%'`，没有生成索引，严格的配方检查阻止了后续构建。已改为在 `package/custom/luci-app-homeproxy` 检出固定 commit。 |
| [50827283662](https://github.com/grayidea/openwrt/actions/runs/50827283662) | 主动取消 | 此任务仍含相同 HomeProxy 接入问题，取消以避免重复消耗资源。 |
| [50828136874](https://github.com/grayidea/openwrt/actions/runs/50828136874) | 主动取消 | 日志显示耗时主要落在 Ruby 可选 YJIT 拉入的 Rust/LLVM 构建；另在源码审查中发现 Xray 需要 Go 1.27，默认工具链仅 1.26.12。随后关闭非必需 YJIT，并只为 Xray 选用官方 feed 内的 Go 1.27.5。不能将取消记录称作 Xray 的实际编译失败。 |
| [50859557045](https://github.com/grayidea/openwrt/actions/runs/50859557045) | 主动取消 | 审查发现 ChinaDNS-NG 上游 feed 配方使用预编译二进制，与本工程源码构建要求不符；改为锁定源码及 SHA256，先单独做源码构建预检。 |
| [50861232392](https://github.com/grayidea/openwrt/actions/runs/50861232392) | 后处理失败；编译步骤成功 | 构建提交 `3a4eec429d137bdfa342f5e2689c625a08125fc6`。日志确认生成 BIOS/UEFI 两种 ext4 镜像，但原生源码构建文件名不带版本号，收集脚本错误地只查找带版本号文件，导致校验阶段失败，QEMU 和 Release 未执行。约 5.3 GB 构建缓存已保存。已修正双命名兼容、增加 6 项回归测试，并保留后处理失败时的原始镜像。 |

修复保留四款代理插件及其必需核心，没有关闭严格检查来跳过错误。

运行 [50941260862](https://github.com/grayidea/openwrt/actions/runs/50941260862) 已完成固件编译及镜像/清单校验，BIOS 已进入 root shell，但旧测试脚本在登录完成前发送检查命令，命令丢失导致超时。固件 artifact 已保留。修复串口握手并增加回归测试后，使用独立验证工作流复用原始镜像；验证原构建记录、配置、锁文件及 SHA256，确保测试前后镜像字节不变，再执行 BIOS/UEFI 检查和发布，不重新编译。实际 PVE VM 启动尚未验证。最终交付以成功运行的 Release、SHA256SUMS、manifest 和启动测试日志为准。

## 最终交付（2026-12-22）

[验证任务 50953681729](https://github.com/grayidea/openwrt/actions/runs/50953681729) 已成功：17 项回归测试通过，原始固件 SHA256 校验通过，BIOS/UEFI 两种镜像均实际启动并完成分区大小、版本、网络默认配置、代理关闭状态、核心执行及防火墙检查；镜像字节未改变，没有重新编译。

[正式交付 Release](https://github.com/grayidea/openwrt/releases/tag/openwrt-25.12.7-50941260862-verified-50953681729-1) 含两种 ext4 镜像、SHA256SUMS、软件包清单、完整配置、源码锁文件、版本记录及两份启动日志。固件源提交为 `a9c5c034fa59e78cd7382136544a7e2d419452d8`，验证脚本提交为 `bc5795c`。

**编译：成功。QEMU BIOS/UEFI：成功。实际 PVE VM 启动：未验证。** 真实代理节点和 DNS API 证书申请尚未实测。
