# Eco Browser for DSH

让 DSH 在你已经登录的 Edge 或 Chrome 标签页里读网页、填表、点按钮。**操作网页时，鼠标指针仍由你控制。**

## 它怎么操作网页？

比如你让 DSH 在搜索框里输入“北京”，再点搜索。扩展会直接在网页结构（DOM）里找到输入框，写入“北京”，通知网页内容已变，再调用搜索按钮的点击方法。即使按坐标点击，也是由浏览器找到该位置的元素并触发点击。

这套操作**无需截图识别画面，也不会移动系统鼠标指针**。截图是独立工具，DSH 调用时才会截取共享页的可见区域。点击和滚动可能改变你正在看的页面。

你可以沿用当前账号的登录状态，只共享选中的标签页。点击「断开接管」即可结束共享。刷新或跳转到新文档后，需要重新授权。部分要求真人手势的网站操作仍需你亲自点击。

## 怎么用？

1. [下载 Windows 10/11 x64 完整包](https://github.com/StarY299/eco-browser-mcp/releases/latest/download/eco-browser-mcp-windows-x64.zip)，把 ZIP 交给能执行本机命令的 DSH 桌面端。包里自带 Python 运行环境。
2. 发送下面这句话。如果 DSH 弹出安装授权提示，核对脚本和安装位置后允许本次安装。

   > 请解压 Eco Browser，按包内 AGENTS.md 运行 setup.cmd，配置当前 DSH，打开扩展目录并引导我加载扩展。

3. 首次使用时，打开 `edge://extensions` 或 `chrome://extensions`，启用开发者模式，点击「加载解压缩的扩展」，选择 `%LOCALAPPDATA%\EcoBrowser\extension`。
4. 回到目标网页，点击扩展图标，选择「允许接管当前标签页」。在 DSH 新对话里说“用 eco-browser 读一下当前网页的标题”。

## 参与开发

欢迎提交 [问题和建议](https://github.com/StarY299/eco-browser-mcp/issues)、参加 [功能讨论](https://github.com/StarY299/eco-browser-mcp/discussions)，或 [Fork 仓库](https://github.com/StarY299/eco-browser-mcp/fork) 后向 `main` 分支提交 [Pull Request](https://github.com/StarY299/eco-browser-mcp/pulls)。请写明改动、复现步骤和测试结果，示例中请隐去账号、密钥和个人网页内容。

[14 个工具、配置、测试与卸载](GUIDE.md) · [隐私说明](PRIVACY.md) · [MIT 许可](LICENSE)
