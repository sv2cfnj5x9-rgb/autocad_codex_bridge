# AutoCAD Codex Bridge 中文说明

AutoCAD Codex Bridge 是一个本地 HTTP 桥接服务，可以让 Codex、脚本或其他 AI Agent 通过 Windows COM 自动化控制 AutoCAD。

它的工作方式是：

```text
Codex / AI Agent / 你的程序
  -> HTTP JSON 指令
  -> FastAPI 桥接服务
  -> pywin32 / Windows COM
  -> AutoCAD
```

你可以用它让 AI 帮你完成一些 CAD 操作，例如新建图纸、画线、画圆、画矩形、添加文字、创建图层、保存文件，或者发送 AutoCAD 命令。

## 快速使用流程

整体步骤就是：

1. 下载项目并安装依赖。
2. 启动桥接服务。
3. 连接 AutoCAD。
4. 跟 Codex 说你想画什么或想执行什么 CAD 操作。

## 第一步：下载项目并安装依赖

```powershell
git clone <your-repo-url>
cd autocad_codex_bridge
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

如果你不是通过 Git 下载，而是下载 ZIP 压缩包，也可以解压后进入 `autocad_codex_bridge` 目录，再执行上面的虚拟环境和依赖安装命令。

这一步通常只需要做一次。

## 第二步：启动桥接服务

每次使用前，先打开一个终端启动服务：

```powershell
cd path\to\autocad_codex_bridge
.\.venv\Scripts\Activate.ps1
$env:AUTOCAD_BRIDGE_DRY_RUN="0"
python -m uvicorn autocad_codex_bridge.server:app --host 127.0.0.1 --port 8766
```

看到下面这行，说明服务启动成功：

```text
Uvicorn running on http://127.0.0.1:8766
```

这个终端窗口不要关闭。它就是 Codex 和 AutoCAD 之间的桥。

> Windows 上建议使用 `python -m uvicorn ...`，不要直接使用 `uvicorn ...`。这样可以避免移动项目目录后出现 `Fatal error in launcher`。

## 第三步：连接 AutoCAD

再打开第二个终端，执行：

```powershell
cd path\to\autocad_codex_bridge
.\.venv\Scripts\Activate.ps1
python client.py '{"action":"connect","visible":true}'
```

如果连接成功，会看到类似返回：

```json
{
  "ok": true,
  "action": "connect",
  "visible": true,
  "version": "24.1s ...",
  "caption": "Autodesk AutoCAD ..."
}
```

这表示桥接服务已经连接到 AutoCAD。

## 第四步：让 Codex 操作 CAD

保持第一个终端里的服务运行，然后就可以告诉 Codex 你的想法，例如：

```text
帮我用 CAD 画一个 AHU 空调机组结构图。
```

或者：

```text
帮我画一个手机三视图，带尺寸标注。
```

Codex 可以通过这个桥接服务往 AutoCAD 中绘制内容。

## 常用测试命令

新建图纸：

```powershell
python client.py '{"action":"new_document"}'
```

创建图层：

```powershell
python client.py '{"action":"add_layer","layer":"AI-WALL"}'
```

画直线：

```powershell
python client.py '{"action":"draw_line","start":[0,0,0],"end":[1000,0,0],"layer":"AI-WALL"}'
```

画圆：

```powershell
python client.py '{"action":"draw_circle","center":[500,500,0],"radius":200,"layer":"AI-WALL"}'
```

画矩形：

```powershell
python client.py '{"action":"draw_rectangle","corner":[0,0,0],"width":1000,"height":800,"layer":"AI-WALL"}'
```

添加文字：

```powershell
python client.py '{"action":"add_text","text":"Hello CAD","insert":[0,0,0],"height":100,"layer":"AI-NOTE"}'
```

缩放到全图：

```powershell
python client.py '{"action":"zoom_extents"}'
```

保存文件：

```powershell
python client.py '{"action":"save_as","file_name":"D:/drawings/result.dwg"}'
```

## 一键启动脚本

项目里也提供了 `start_bridge.ps1`。

干跑模式，不连接真实 AutoCAD：

```powershell
.\start_bridge.ps1
```

真实连接 AutoCAD：

```powershell
.\start_bridge.ps1 -RealAutoCAD
```

## 干跑模式

如果只是想测试项目能不能启动，不想真的控制 AutoCAD，可以用干跑模式：

```powershell
$env:AUTOCAD_BRIDGE_DRY_RUN="1"
python -m uvicorn autocad_codex_bridge.server:app --host 127.0.0.1 --port 8766
```

然后测试：

```powershell
python client.py '{"action":"health"}'
```

如果返回：

```json
{
  "ok": true,
  "dry_run": true,
  "prog_id": "AutoCAD.Application"
}
```

说明桥接服务本身是正常的。

## AutoCAD 版本兼容说明

这个项目最初是在下面环境测试的：

```text
AutoCAD 2022 - 简体中文
AutoCAD COM version: 24.1
Windows + Python 3.13
```

但代码没有绑定死 AutoCAD 2022。

默认使用：

```text
AutoCAD.Application
```

这会让 Windows 自动连接当前注册的 AutoCAD。大多数情况下，不管你是 AutoCAD 2021、2022、2023、2024 或 2025，都建议先使用默认配置。

如果电脑里装了多个 AutoCAD 版本，或者默认 COM 注册异常，可以手动设置：

```powershell
$env:AUTOCAD_PROG_ID="AutoCAD.Application"
```

高级用户也可以尝试指定版本 ProgID，例如：

```powershell
$env:AUTOCAD_PROG_ID="AutoCAD.Application.24.1"
```

常见版本参考：

| AutoCAD 版本 | 常见内部版本号 |
| --- | --- |
| AutoCAD 2021 | 24.0 |
| AutoCAD 2022 | 24.1 |
| AutoCAD 2023 | 24.2 |
| AutoCAD 2024 | 24.3 |
| AutoCAD 2025 | 25.x |

不同安装环境可能略有差异。如果连接失败，建议先手动打开 AutoCAD，再执行：

```powershell
python client.py '{"action":"connect","visible":true}'
```

## 支持的动作

当前支持：

```text
health
connect
new_document
open_document
save
save_as
add_layer
set_current_layer
draw_line
draw_circle
draw_rectangle
add_text
zoom_extents
command
```

其中 `command` 可以发送 AutoCAD 命令，例如：

```powershell
python client.py '{"action":"command","command":"._LINE 0,0 100,100 "}'
```

不过建议优先使用结构化动作，例如 `draw_line`、`draw_rectangle`，因为它们更安全、更容易校验。

## 环境变量

| 变量名 | 默认值 | 说明 |
| --- | --- | --- |
| `AUTOCAD_BRIDGE_DRY_RUN` | `1` | `1` 为干跑模式，`0` 为真实控制 AutoCAD |
| `AUTOCAD_PROG_ID` | `AutoCAD.Application` | AutoCAD COM ProgID |
| `AUTOCAD_BRIDGE_URL` | `http://127.0.0.1:8766/execute` | `client.py` 请求的桥接服务地址 |

## 常见问题

### 1. 出现 `Fatal error in launcher`

通常是项目目录移动过，导致 `.venv` 里的启动器还指向旧路径。

解决方法：

```powershell
Remove-Item .\.venv -Recurse -Force
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

然后用：

```powershell
python -m uvicorn autocad_codex_bridge.server:app --host 127.0.0.1 --port 8766
```

### 2. 出现 `HTTP 422`

通常是 JSON 格式不正确。

PowerShell 中建议这样写：

```powershell
python client.py '{"action":"health"}'
```

也就是外面用单引号，JSON 内部用双引号。

### 3. 无法连接 AutoCAD

可以按顺序检查：

1. 先手动打开 AutoCAD。
2. 再运行 `python client.py '{"action":"connect","visible":true}'`。
3. 确认 Python 和 AutoCAD 是同一个 Windows 用户启动的。
4. 如果安装了多个版本，尝试设置 `AUTOCAD_PROG_ID`。

### 4. AutoCAD 打开了，但看不到图形

执行：

```powershell
python client.py '{"action":"zoom_extents"}'
```

也可以检查是否画到了当前活动图纸里，或者 AutoCAD 是否有弹窗阻塞命令执行。

## 安全建议

- 测试自动化时，先复制一份 DWG 文件，不要直接操作正式图纸。
- 优先使用结构化动作，不要长期依赖任意 `command`。
- 删除、覆盖保存、批量修改等高风险操作，建议后续增加二次确认。
- 如果图纸涉密，不要把完整图纸内容发送给云端模型，除非你的项目政策允许。

## 示例脚本

项目里包含两个演示脚本：

```powershell
python draw_iphone17_three_views.py
python draw_ahu_structure.py
```

它们会直接画到 AutoCAD 当前活动图纸中。

## 开源协议

本项目使用 MIT License，详见 [LICENSE](LICENSE)。
