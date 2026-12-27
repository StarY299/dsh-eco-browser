# Eco Browser 安装指引

当用户把此包交给 DSH 并要求安装时，执行以下操作。仅阅读、审查代码时无需执行安装。

1. 在解压目录确认存在 setup.cmd、runtime/python.exe、extension/manifest.json。使用 PowerShell 调用 `& .\setup.cmd`，等待退出并检查退出码。安装器按当前用户写入浏览器注册信息、独立程序目录和 DSH Desktop 配置。若 DSH 请求本机注册和安装目录的写入权限，告知用户按提示授权此安装命令。遇到拒绝时报告阻塞原因。
2. 检查输出中的 Desktop configured 状态。若只生成了配置，查找当前 DSH_HOME 或桌面端的实际配置文件，使用 `& .\setup.cmd --desktop '实际的 cordis.patch.yml 路径'` 重试。保留已有插件。若安装包缺少运行时，提示用户下载 Release 的完整 Windows ZIP。
3. 用资源管理器打开当前用户的 %LOCALAPPDATA%\EcoBrowser，定位其中的 extension 文件夹。告知用户在 Edge 或 Chrome 的扩展管理页开启开发者模式，点“加载解压缩的扩展”并选择这个 extension 文件夹。若已经加载，点击扩展管理页的刷新即可。
4. 请用户在目标网页点击 Eco Browser 并选择“允许接管当前标签页”。调用 eco-browser 的 browser_status 和 browser_targets，确认 connected 为 true 且已返回目标页。DSH 工具名通常为 mcp__eco-browser__browser_status 和 mcp__eco-browser__browser_targets。若当前会话尚未刷新工具，提示在 DSH 新对话中验证。
5. 若本机助手连接失败，让用户展开扩展弹窗中的扩展 ID。仅在需要修复时，使用 `& .\setup.cmd 显示的扩展ID` 注册实际 ID。给用户简短反馈，说明已完成的步骤和仍需要点击的位置。
