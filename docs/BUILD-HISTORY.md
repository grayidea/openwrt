# 实际构建记录

日期：2026-12-21（北京时间）。下表记录真实 GitHub Actions 运行，不能将源码提交或语法检查等同于固件编译成功。

| 运行 | 状态 | 原因 / 处理 |
| --- | --- | --- |
| [50825651358](https://github.com/grayidea/openwrt/actions/runs/50825651358) | 主动取消 | 在长时间编译前修正共享核心 feed 覆盖语义和 PassWall2 中文翻译目录兼容性。 |
| [50826253994](https://github.com/grayidea/openwrt/actions/runs/50826253994) | 失败 | HomeProxy 是独立软件包仓库，直接作为 feed 根目录时扫描产生 `target pattern contains no '%'`，没有生成索引，严格的配方检查阻止了后续构建。已改为在 `package/custom/luci-app-homeproxy` 检出固定 commit。 |
| [50827283662](https://github.com/grayidea/openwrt/actions/runs/50827283662) | 主动取消 | 此任务仍含相同 HomeProxy 接入问题，取消以避免重复消耗资源。 |
| [50828136874](https://github.com/grayidea/openwrt/actions/runs/50828136874) | 运行中 | 构建提交 `b5c3d5e57b015b2d8a4c0855947ff0133bae311c`。已进入宿主构建工具源码编译，尚未确认镜像生成。 |

修复保留四款代理插件及其必需核心，没有关闭严格检查来跳过错误。

当前未确认固件编译成功，未执行实际 PVE VM 启动验证。最终交付以成功运行的 Release、SHA256SUMS、manifest 和启动测试日志为准。
