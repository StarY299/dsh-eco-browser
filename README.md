# Eco Browser for DSH

让 DeepSeek Harness（DSH）在已经打开的 Edge 或 Chrome 中操作你授权的标签页。扩展使用 Manifest V3，本机助手提供 14 个 MCP 工具。Windows 10/11 x64 完整包自带运行环境，用户可以直接交给 DSH 安装。

## 交给 DSH 安装

下载 [Windows 完整包](https://github.com/StarY299/eco-browser-mcp/releases/latest/download/eco-browser-mcp-windows-x64.zip)，在支持读取本地文件和执行命令的 DSH 桌面会话中附上 ZIP，发送这句话。

> 请解压 Eco Browser，按包内 AGENTS.md 运行 setup.cmd 并配置当前 DSH。打开安装好的扩展目录，告诉我浏览器里要点哪里，授权后请读取当前网页标题验证连接。

DSH 接受文件夹时，也可以将 ZIP 解压后把文件夹交给它。若 DSH 弹出安装权限请求，请核对 setup.cmd 和安装目录后允许本次安装。安装器将程序复制到当前用户的本机目录，计算扩展 ID 并注册浏览器助手。首次使用需要在浏览器完成以下操作。

1. 打开 Edge 的 `edge://extensions` 或 Chrome 的 `chrome://extensions`，开启开发者模式，点击「加载解压缩的扩展」，选择 `%LOCALAPPDATA%\EcoBrowser\extension`。可将路径直接粘贴到文件夹选择框。
2. 回到已登录的页面，在扩展图标中点击「允许接管当前标签页」。在 DSH 新对话里说“用 eco-browser 读一下当前标签页的标题”。首次加载工具时可重新打开 DSH。

也可以手动解压 Windows 完整包并双击 setup.cmd。当前版本通过 GitHub Releases 分发。GitHub 页面中的 Source code 是开发者源码包。

## 安装位置和其他客户端

本机助手保存在 %LOCALAPPDATA%\EcoBrowser。安装程序会在当前用户的 Edge 和 Chrome NativeMessagingHosts 下注册 org.ecowork.browser，浏览器只允许安装时指定的扩展 ID 启动助手。单机同时支持一个授权文档。使用其他浏览器配置前请先断开旧授权。

- DSH 桌面版使用 DSH_HOME 指向的目录，也会读取桌面端的安装位置记录，再回退到用户目录下的 .dsh。安装器只更新 profiles/desktop/cordis.patch.yml 里自己标记的段落，并首次备份原文件。
- 自定义配置位置可用 `setup.cmd --desktop "实际的 cordis.patch.yml 路径"`。仅生成配置并注册本机助手可加 `--register-only`。
- 支持 stdio 的客户端可合并安装目录生成的 mcp.json 中的 mcpServers 条目。DSH Web 可使用以下命令加载本机生成的配置。

```powershell
dsh web --patch "$env:LOCALAPPDATA\EcoBrowser\eco-browser.patch.yml"
```

## 工具调用

先用 browser_status 检查连接。使用 browser_targets 返回的 targetId 字符串作为后续调用的 target。DSH 中工具名带有 mcp__eco-browser__ 前缀。

| 操作 | 工具和参数 |
| --- | --- |
| 检查连接和定位共享页 | browser_status、browser_ensure、browser_targets |
| 读页面 | browser_read 可带 CSS selector，最多返回 4 万字符。browser_frames 提供 iframe 元数据 |
| 读取固定属性 | browser_eval 支持 document.title、location.hostname、location.href、document.body.innerText |
| 操作网页 | browser_click 用 CSS 选择器，browser_click_xy 用 CSS 像素坐标。browser_fill 用 selector 和 text，跳过密码、文件和隐藏字段 |
| 滚动、截图 | browser_scroll 的 direction 支持 top、bottom、up、down。browser_screenshot 返回当前可见区域的 PNG，受原生消息体积限制 |
| 标签页 | browser_navigate、browser_new_tab 仅接收 HTTP(S) 地址。browser_close_tab 关闭当前共享页。新文档需要用户再次授权 |

点击会触发页面的 DOM click 事件。依赖真实用户手势的网站可能要求手动操作。浏览器内部页面和隐私窗口不支持授权。若弹窗显示连接失败，请核对扩展 ID、Python 路径和注册信息。如果工具返回未连接，请在目标网页点击授权。

## 通信流程和代码注释

1. **extension/popup.js** 处理用户点击，**extension/worker.js** 记录授权的 tabId 与 documentId，并在页面加载、关闭或主动断开时撤销授权。脚本通过 activeTab 和 scripting 在隔离环境执行预定义操作。
2. **setup.py** 根据本机安装路径生成浏览器清单、启动文件、DSH 配置和通用 MCP 配置。脚本使用用户自己的扩展 ID 限制允许的调用来源。
3. **bridge.py** 处理两种通信格式。DSH 启动的进程通过标准输入输出收发逐行 JSON-RPC。浏览器启动的进程用四字节长度前缀传输 JSON。两者通过本机 Windows 命名管道通信。每次授权产生独立的随机认证值。
4. 请求按顺序执行，每次调用都校验目标和参数。操作超时后先检查页面结果，避免重复点击。用户可从弹窗断开本次接管。

[隐私说明](PRIVACY.md) · [MIT 许可](LICENSE) · [Chrome Native Messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging) · [Edge 扩展加载指南](https://learn.microsoft.com/en-us/microsoft-edge/extensions/getting-started/extension-sideloading)

## 测试和卸载

开发者可在 Windows 使用 Python 3.10+ 运行 `python build.py` 构建完整包。脚本从 python.org 下载固定版本的嵌入式 Python，校验 SHA-256 并保留原版许可证。

在源码目录运行 `python -B -m unittest discover -s tests -v`。集成测试额外需要 Node.js 22+ 和一个临时浏览器配置。先注册当前源码的扩展 ID。启动只含该扩展的临时 Edge，启用动态调试端口并打开空白页，然后在扩展工作线程运行期间执行 `node tests/edge-smoke.mjs 调试端口`。该测试只在本机测试页面执行授权、读写、点击、截图和断开。

卸载时先点击断开，运行 `setup.cmd --remove`，再从扩展管理页移除扩展。使用自定义桌面配置时传入安装时的 --desktop 路径。需要清理本机生成的文件时可删除 %LOCALAPPDATA%\EcoBrowser。

## English quick start

Windows x64, Edge or Chrome. The release bundles its own Python runtime. Extract the full Windows ZIP, run setup.cmd and load the installed extension folder in developer mode. Start a DSH chat, authorize one HTTP(S) tab from the popup and call browser_targets. Generic MCP clients can use the locally generated mcp.json. Click Disconnect to end the session.
