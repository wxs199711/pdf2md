# pdf2md — PDF 转 Markdown 脚本

把 PDF 拖到 `pdf2md.bat` 上，脚本自动调用 MinerU 4.x，在 `output\` 下生成 Markdown（`.md`）。仓库只包含脚本与说明：首次克隆后需按第四节准备虚拟环境与模型（约 2.0 GB），准备完成即可离线使用。

## 一、它能做什么

- 接收一个或多个 PDF（文件、目录或通配符），批量转成 `.md`
- 保留标题层级、段落、表格、公式与图片；图片等资源与 `.md` 同目录，Markdown 中的相对引用有效
- 默认使用国内模型源，自动汇总成功／失败清单，失败时给出排查建议
- 支持按档位、页码、设备、输出目录等灵活调整

## 二、最快上手

**方式 A（推荐）**：把一个或（按住 Ctrl）多个 PDF 文件直接拖到 `pdf2md.bat` 图标上，等待窗口提示完成，结果在 `output\`。

**方式 B（命令行，cmd 中执行）**：

```bat
cd /d "<本仓库目录>"
".venv\Scripts\python.exe" pdf2md.py "D:\材料\合同.pdf"
```

**方式 C（试手）**：用任意一份 PDF 拖到 bat 上即可；仓库内不含示例文件。

不带参数双击 `pdf2md.bat` 显示帮助；执行 `pdf2md.py --help` 查看全部选项。

## 三、目录结构

```text
<仓库目录>\
├─ pdf2md.bat          Windows 拖放入口
├─ pdf2md.py           核心脚本
├─ README.md           本文件
├─ .gitignore          排除虚拟环境、转换结果与测试样例
├─ .venv\              独立 Python 虚拟环境（本地生成，不入库）
└─ output\             转换结果（本地生成，不入库）
   └─ <PDF文件名>\<PDF文件名>.md   （图片等资源与 .md 同目录）
```

模型不在仓库内，而在用户主目录下的 `.mineru\models`（约 2.0 GB；Windows 上即 `%USERPROFILE%\.mineru\models`）。

## 四、环境准备

| 项目 | 说明 |
| --- | --- |
| MinerU | 4.2.3（4.x 基础包，本项目实测版本） |
| Python | 3.13.14，官方要求 `>=3.11,<3.15`；使用仓库根目录的独立 venv `.venv`，不污染系统 Python |
| 模型 | 首次需下载约 2.0 GB，可用 `models verify --tier standard` 校验 |
| 模型源 | 默认 ModelScope（国内），由脚本注入 `MINERU_MODEL_SOURCE=modelscope` |
| 推理设备 | 自动：ONNX／DirectML ＋ llama.cpp；有兼容独显时走 GPU，也可 `--device cpu` 强制 CPU |
| 遥测 | 已关闭（`MINERU_TELEMETRY_DISABLED=1`） |

首次克隆、换机器或误删 `.venv`／模型目录时，执行以下三步：

```bat
cd /d "<本仓库目录>"
python -m venv .venv
".venv\Scripts\python.exe" -m pip install -U "mineru>=4.0,<5" -i https://mirrors.aliyun.com/pypi/simple
".venv\Scripts\python.exe" pdf2md.py --download-models
```

> 版本提示：4.x 的扩展模块是 `torch`／`full`，旧教程里的 `mineru[core]`、`mineru[all]` 已不适用；基础包已自带 ONNX 运行时与 llama.cpp，无需额外 extras。

## 五、参数一览

`pdf2md.bat` 会把参数原样传给 Python，以下参数对 bat 和 `.py` 同样有效。

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `inputs` | 必填 | PDF 文件、目录或通配符，可一次给多个（`--check`／`--download-models` 时除外） |
| `-o, --output` | `output\` | 输出目录 |
| `--flat` | 关 | 不按 PDF 名建子目录，所有结果平铺 |
| `--tier` | `standard` | 档位：`flash` / `basic` / `standard` / `advanced` |
| `--ocr-mode` | `auto` | `auto` / `txt`（只读文本层）/ `ocr`（走 OCR） |
| `--pages` | 全部页 | 页码范围，如 `"1-5,8"`、`"all"` |
| `--source` | `modelscope` | 模型源：`modelscope` / `huggingface` / `local` / `auto` |
| `--device` | `auto` | ONNX 设备：`auto` / `cpu` / `gpu` |
| `--recursive` | 关 | 传入目录时递归查找子目录中的 PDF |
| `--timeout` | `0`（不限时） | 单份 PDF 超时秒数 |
| `--check` | — | 只做环境自检，不转换 |
| `--download-models` | — | 预下载并校验当前档位所需模型 |

常用组合（cmd）：

```bat
REM 快速预览：免模型、秒出结果
pdf2md.bat "D:\材料\合同.pdf" --tier flash --ocr-mode txt

REM 批量转整个文件夹（不含子目录），省资源档位
pdf2md.bat "D:\材料" --tier basic

REM 只转前 5 页，结果平铺到指定目录
pdf2md.bat "D:\材料\卷宗.pdf" --pages "1-5" -o "D:\输出" --flat

REM 环境自检／补下模型
pdf2md.bat --check
pdf2md.bat --download-models
```

## 六、档位怎么选

| 档位 | 需要模型 | 适用场景 | 速度参考 |
| --- | --- | --- | --- |
| `flash` | 否 | 文本型 PDF 快速预览、建索引 | 单页示例 5.3 秒 |
| `basic` | ONNX 小模型 | 需 OCR、公式、表格，机器资源有限 | 较快 |
| `standard`（默认） | 小模型 ＋ VLM | 复杂版面、高质量解析 | 单页示例 24.0 秒（含模型加载） |
| `advanced` | 与 `standard` 同一套模型 | 投入更多推理计算追求质量 | 最慢 |

选择建议：

1. 合同、裁判文书等文本型 PDF，保持默认 `standard`。实测它比 `flash` 多做了标题分级与条款分行，`flash` 会把多条条款挤成一行。
2. 扫描件保持默认 `auto`，**不要**加 `--ocr-mode txt`——扫描件无文本层，会转出空内容。
3. 长文档卡顿、内存或显存不足时，改用 `--tier basic`、`--device cpu`，或用 `--pages "1-10"` 分批转换。

## 七、输出规则

- 默认路径：`output\<PDF文件名>\<PDF文件名>.md`；图片等资源放在同一目录，保证相对引用有效。
- 不同目录下的同名 PDF 自动追加 `_2`、`_3` 后缀，不会互相覆盖。
- 加 `--flat` 时所有 `.md` 直接平铺在输出目录。
- 每份转换后打印耗时、文件大小与同目录资源；结尾汇总成功／失败清单。
- 只要有一份失败，脚本以非零退出码结束，并打印排查建议。

## 八、常见问题

| 现象 | 处理 |
| --- | --- |
| 提示模型下载失败或解析报错 | 先执行 `pdf2md.bat --download-models`；网络不通时临时用 `--tier flash --ocr-mode txt` 跑通流程 |
| 扫描件转出来是空的 | 去掉 `--ocr-mode txt`，保持默认自动 OCR |
| 长文档很慢或内存不足 | `--tier basic` 或 `--device cpu`；必要时 `--pages` 分批 |
| 中文乱码 | 通过 `pdf2md.bat` 启动（已设 `chcp 65001` 与 `PYTHONUTF8=1`）；重定向到文件时用 UTF-8 打开 |
| 双击 bat 一闪而过 | 该文件已按 CRLF ＋ 全 ASCII ＋ `goto` 标签处理；若仍闪退，在 cmd 中手动运行 `pdf2md.bat --check` 查看报错 |
| 想确认环境和硬件 | `pdf2md.bat --check`，输出版本、模型源、配置目录与硬件诊断 |

## 九、实现要点与验证记录

- 调用的是 `mineru-kit parse`（无状态转换，默认处理全部页），**不是** `mineru parse`（文档库客户端，默认只取前 10 页）——自动化转换不要混用。
- 每份 PDF 起一个独立子进程，单份失败不影响后续文件；命令、退出码与耗时都打印在日志里。
- `--download-models` 会把 `advanced` 映射为 `standard`（两者共用模型），`flash` 直接跳过下载。
- 脚本自动定位同目录 `.venv\Scripts\mineru-kit.exe`，找不到时回退到 PATH 并给出安装提示。
- 验证记录（2026-11-27，单页中文合同样例）：`flash` 5.3 秒／358 字节；`standard` 24.0 秒／367 字节，标题分级与条款分行正确，GPU 加速生效。

## 十、依据

- MinerU 4.x 官方文档：快速入门、命令行工具、档位与运行环境、模型下载与配置（`opendatalab.github.io/MinerU/zh`），2026-11-27 核验。
- `mineru-kit parse --help`、`mineru-kit models download --help`、`models verify --tier standard` 复核参数与模型状态。
