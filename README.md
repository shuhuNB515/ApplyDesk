# 投简 · ApplyDesk

本地优先的 macOS 求职工作台，提供岗位清单、简历管理、求职看板、跟进日程、批量定制简历与浏览器辅助填表。独立项目，不隶属于任何招聘平台。

**[直接下载 macOS 安装包（Apple Silicon）](https://github.com/shuhuNB515/ApplyDesk/releases/download/v0.5.1/ApplyDesk-0.5.1-arm64.dmg)** · [所有版本](https://github.com/shuhuNB515/ApplyDesk/releases)

## 源码导航

- [macOS 客户端](ApplyDesk.swift) · [工作台界面](index.html) · [本地服务](server.py)
- [网申填表](forms.py) · [投递确认](submit.py) · [BOSS 沟通](boss_browser.py) · [Chrome 扩展](ChromeBridge/)
- [自动化测试](tests/) · [打包脚本](build_mac.py)

## 安装

从 [Releases](https://github.com/shuhuNB515/ApplyDesk/releases) 下载 Apple Silicon 版 DMG，将 ApplyDesk 拖到「应用程序」。该版本使用本地签名，未经 Apple 公证；如系统拒绝打开，可选择从源码构建。应用内置 Python 服务，监听 `127.0.0.1:18563`。无需模型即可手动管理岗位和材料。

- 本机 AI：安装 `brew install llama.cpp`，将自行取得的 `Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf` 放入 `~/Library/Application Support/ApplyDesk/Models/`。模型不在安装包中。也可在模型设置中填写本地 OpenAI 兼容服务地址和模型名。
- 外接 AI：仅在应用内填写 HTTPS Base URL、模型名及自己的 Key。密钥仅保留在当前窗口内存中，不要写入源码或提交至 Git。外接模型会收到当前简历及相关提示，请先脱敏。
- PDF 文字提取需要 `brew install poppler`，扫描件需另行 OCR。浏览器辅助需要 Google Chrome。可选扩展位于 `ChromeBridge/`，手动导出当前列表，再从工作台导入 JSON。

## 联网找岗位

「找岗位」中输入关键词，点「联网找岗位」。国内接腾讯招聘，海外接 Stripe、Airbnb 公开职位。只发送查询条件，不上传简历。可翻页、查看官网、加入投递清单。已有收藏离线可用，在线列表不代表已投递。

## 操作与边界

在求职材料录入简历，添加职位链接；右侧可输入「查看投递进展」「按清单批量定制简历」。网申提交需逐次核对；BOSS 固定话术仅在手动授权的指定会话中限时生效。浏览器模块使用模拟网页测试，真实平台可能不兼容。请自行确认发送内容、投递对象和平台规则。未实现无人值守全平台投递或手机短信转发。

简历和记录存于本机，未加密；定时任务需要服务运行。请勿上传个人数据、账号配置或浏览器资料。

## 源码运行与构建

Apple Silicon Mac、Xcode Command Line Tools、Python 3.12、Node.js（测试用）。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python server.py  # 浏览器打开 http://127.0.0.1:18563，停止后再打开 App
```

首次打包前确认 out/ApplyDesk.app 不存在：

```sh
python notices.py
python build_mac.py
python -m pip install python-docx pymupdf
python -m unittest discover
```

MIT，第三方组件按各自许可证分发。
