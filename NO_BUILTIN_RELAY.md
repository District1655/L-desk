# RustDesk 去除内置中继/公共服务器（仅允许用户自配置）

基于上游 `rustdesk/rustdesk` 提交 `c3ba6f9`（2026-12-28）+ 子模块 `hbb_common` `78120dc`。

## 改造目标

- **不再内置任何公共/中继服务器**：删除 RustDesk 官方公共 ID/中继服务器（`rs-ny.rustdesk.com`）、对应公钥（`RS_PUB_KEY`）、公共 API 服务器（`admin.rustdesk.com`）以及所有回退路径。
- **只能由用户配置服务器后使用**：用户在「设置 → 网络」里填写自己的 `ID/中继服务器`（`custom-rendezvous-server`，可选 `中继服务器 relay-server` / `Key`）后功能才启动；未配置时客户端/被控端完全不联网、不注册 ID、不监听直连端口、连接请求直接报错提示。

## 改动清单

### 1) `libs/hbb_common/src/config.rs`（子模块）
- `RENDEZVOUS_SERVERS` 由 `["rs-ny.rustdesk.com"]` 改为空数组；`RS_PUB_KEY` 改为空字符串。
- 新增 `Config::has_custom_rendezvous_server()`：判断 `custom-rendezvous-server` 是否非空。
- `get_rendezvous_server()` / `get_rendezvous_servers()` 重写为**只读用户配置项** `custom-rendezvous-server`，不再回退到：
  - `EXE_RENDEZVOUS_SERVER`（exe 名内嵌许可证）
  - `PROD_RENDEZVOUS_SERVER`
  - 缓存 `CONFIG2.rendezvous_server`
  - 旧版 `rendezvous-servers` 逗号列表
  - 内置 `RENDEZVOUS_SERVERS`
- 未配置时返回空字符串 / 空 Vec。

### 2) `src/common.rs`
- 新增常量与函数：
  - `MSG_SERVER_REQUIRED`：未配置时的统一中文提示。
  - `MSG_PUBLIC_SERVER_REMOVED`：连接 `id@public` 时的提示。
  - `is_server_configured()`：封装 `Config::has_custom_rendezvous_server()`。
- `get_custom_rendezvous_server()`：只返回传入的用户配置，不再读许可证 / PROD 服务器。
- `get_api_server_()`：去掉 `https://admin.rustdesk.com` 回退，未配置返回空。
- `get_key()`：去掉 `RS_PUB_KEY` 回退。
- `using_public_server()`：恒为 `false`（本构建无公共服务器）。
- `get_rendezvous_server(ms_timeout)`：去掉 Windows 下按 exe 名许可证覆盖 `host` 的逻辑；无配置时提前返回空。
- `test_nat_type()`：未配置服务器时直接返回，不做任何 NAT/中继探测。

### 3) `src/client.rs`
- `Client::_start()` 入口处增加闸门：未配置 `custom-rendezvous-server` 直接 `bail!(MSG_SERVER_REQUIRED)`（含直连 IP / 文件传输 / 端口转发等全部发起连接的路径）。
- `id@public`（`other_server == PUBLIC_SERVER`）分支不再使用内置 `RENDEZVOUS_SERVERS`（空数组会越界），改为报错 `MSG_PUBLIC_SERVER_REMOVED`。
- 解析出的 `rendezvous_server` 为空时同样报错。
- `secure_connection()`：不再回退到公共服务器公钥，只用用户配置的 `key`。
- 移除 `RENDEZVOUS_SERVERS` 导入。

### 4) `src/rendezvous_mediator.rs`
- `RendezvousMediator::start_all()` 开头增加等待闸门：未配置服务器时只打一条日志并每秒轮询，**不启动** NAT 探测、地址簿同步、ID 注册、直连监听（`direct_server` / LAN 发现）等全部网络行为；配置后自动继续启动。
- `direct_server` 监听条件增加「必须已配置服务器」，运行中清空配置也会停止直连监听。

### 5) `src/ipc.rs`
- `get_rendezvous_server()` / `get_rendezvous_servers()` 在解析服务端 IPC 返回的逗号分隔串时过滤空项，避免未配置时被解析成假的 `:21116` 地址。

### 6) `libs/hbb_common/src/websocket.rs`
- 更新单测：未配置服务器时 `get_rendezvous_server()` 为空、`get_rendezvous_servers()` 为空、`check_ws("")` 为空。

## 改造后的行为

| 状态 | 行为 |
| --- | --- |
| 未配置 `ID/中继服务器` | 服务不注册 ID、不连任何服务器、不监听直连/局域网端口；发起任何连接（含直连 IP、`id@public`）立即报错“未配置中继服务器……” |
| 配置了 `custom-rendezvous-server` | 只连接用户自己的服务器；中继按 `relay-server` 配置 → 用户 hbbs 返回的中继 → 用户服务器 21117 端口的顺序确定 |
| `id@public` | 始终拒绝（内置公共服务器已移除） |
| 公共 API（通讯录/审计/心跳/策略同步） | 未配置 `api-server` 时按自定义服务器推导，不再落到 `admin.rustdesk.com` |

## 配置方法

- 界面：设置 → 网络 → 填写「ID/中继服务器」（如 `192.168.31.10` 或 `relay.example.com`）、可选「中继服务器」「API 服务器」「Key」。
- 命令行/批量部署：`rustdesk --option custom-rendezvous-server <host>`、`rustdesk --option relay-server <host>`、`rustdesk --option key <base64 pubkey>`，或写 config 的 options。

## 未改动 / 边界说明

- 自建 hbbs/hbbr 之间正常的中继协议、中继选择逻辑保留（否则自建中继无法工作）。
- 更新检查（`api.rustdesk.com/version/latest`）与文档链接、翻译文本未动（不属于中继/连接能力）。
- Windows 下 exe 名许可证在安装流程里仍会写入 `custom-rendezvous-server` 等配置项（写入配置后等同用户配置）；但不再作为代码级回退来源。
- 若构建时通过 default-settings 注入 `custom-rendezvous-server` 默认值，它会被视为已配置（属于部署方配置，不是公共服务器）。

## 构建

本机只有 rustc 做了语法解析验证，未装 MSVC/Flutter，未产出二进制。构建步骤与上游一致：

1. 安装 Rust（stable）、Flutter（版本按上游 `flutter/` 要求）、VS Build Tools（C++）、vcpkg（按 `vcpkg.json` 装依赖，或按上游 docs/dev/build）。
2. `cargo build --release`（或 `python build.py --release`；Android 需 `cargo ndk` + Flutter build apk，参见上游 docs）。
3. `libs/hbb_common` 是 git 子模块，改动在子模块工作区中，需一并提交/保留（见两个 patch 文件）。

## 补丁文件

- `no-builtin-relay.patch`：主仓库改动
- `no-builtin-relay-hbb_common.patch`：子模块 `libs/hbb_common` 改动