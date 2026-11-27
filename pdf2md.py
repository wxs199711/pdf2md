#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""pdf2md — 调用 MinerU 4.x 把 PDF 转换成 Markdown。

用法示例：
    python pdf2md.py "D:\\材料\\合同.pdf"
    python pdf2md.py "D:\\材料" --tier basic
    python pdf2md.py --check              # 环境自检
    python pdf2md.py --download-models    # 预先下载模型（首次联网较慢）

Windows 下更简单的用法：把一个或多个 PDF 直接拖到 pdf2md.bat 上。

输出规则：
    默认写到 <脚本目录>/output/<PDF文件名>/<PDF文件名>.md，
    图片等资源与 .md 放在同一目录，保证 Markdown 里的相对引用有效。
    加 --flat 可让所有 .md 直接平铺在输出目录中。
"""

from __future__ import annotations

import argparse
import glob
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
VENV_SCRIPTS = SCRIPT_DIR / ".venv" / "Scripts"
IS_WINDOWS = os.name == "nt"
EXE_SUFFIX = ".exe" if IS_WINDOWS else ""

MINERU_KIT = VENV_SCRIPTS / ("mineru-kit" + EXE_SUFFIX)
MINERU_CLI = VENV_SCRIPTS / ("mineru" + EXE_SUFFIX)

TIERS = ("flash", "basic", "standard", "advanced")
OCR_MODES = ("auto", "txt", "ocr")
SOURCES = ("modelscope", "huggingface", "local", "auto")
DEVICES = ("auto", "cpu", "gpu")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="pdf2md",
        description="调用 MinerU 把 PDF 转成 Markdown（.md）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "档位说明：\n"
            "  flash     最快，纯文本层提取；不下载模型；扫描件无内容\n"
            "  basic     OCR、公式、表格；只需小模型，CPU 可跑\n"
            "  standard  复杂版面高质量解析；小模型 + VLM（默认）\n"
            "  advanced  与 standard 同模型，投入更多推理计算\n"
            "\n"
            "首次使用 standard/basic 需要联网下载模型，脚本已默认走\n"
            "ModelScope 国内源；可先执行 --download-models 预下载。\n"
            "若模型下载失败，可临时改用 --tier flash 先跑通流程。\n"
        ),
    )
    p.add_argument("inputs", nargs="*", help="PDF 文件、目录或通配符，可一次给多个")
    p.add_argument("-o", "--output", help="输出目录，默认为脚本目录下的 output/")
    p.add_argument("--flat", action="store_true", help="不按 PDF 名建子目录，所有结果平铺")
    p.add_argument("--tier", choices=TIERS, default="standard", help="解析档位，默认 standard")
    p.add_argument("--ocr-mode", choices=OCR_MODES, default="auto",
                   help="ocr 走 OCR；txt 只读文本层；默认 auto 由 MinerU 决定")
    p.add_argument("--pages", help='页码范围，如 "1-5,8" 或 "all"，默认全部页')
    p.add_argument("--source", choices=SOURCES, default="modelscope",
                   help="模型下载源，默认 modelscope（中国大陆推荐）")
    p.add_argument("--device", choices=DEVICES, default="auto",
                   help="ONNX 设备：auto / cpu / gpu，默认 auto")
    p.add_argument("--recursive", action="store_true", help="传入目录时递归查找子目录中的 PDF")
    p.add_argument("--timeout", type=int, default=0, help="单份 PDF 超时秒数，0 表示不限时")
    p.add_argument("--check", action="store_true", help="只做环境自检，不转换")
    p.add_argument("--download-models", action="store_true", help="预下载并校验当前档位所需模型")
    return p


def force_utf8_stdout() -> None:
    """让中文日志在 Windows 控制台（chcp 65001）下正常显示。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def base_env(args: argparse.Namespace) -> dict:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env.setdefault("MINERU_TELEMETRY_DISABLED", "1")
    # 显式 --source 优先；未指定时保留用户已有配置，否则用国内源
    if args.source:
        env["MINERU_MODEL_SOURCE"] = args.source
    else:
        env.setdefault("MINERU_MODEL_SOURCE", "modelscope")
    if args.device != "auto":
        env["MINERU_MODEL_ONNX_DEVICE"] = args.device
    return env


def locate(name: str, primary: Path) -> Path | None:
    if primary.exists():
        return primary
    found = shutil.which(name)
    return Path(found) if found else None


def run(cmd: list[str], env: dict, timeout: int) -> int:
    printable = " ".join('"' + c + '"' if " " in c else c for c in cmd)
    print("  执行：" + printable, flush=True)
    print("  " + "-" * 60, flush=True)
    try:
        rc = subprocess.run(
            cmd,
            env=env,
            cwd=str(SCRIPT_DIR),
            timeout=timeout if timeout > 0 else None,
            check=False,
        ).returncode
    except subprocess.TimeoutExpired:
        print("  [超时] 超过设定秒数，已终止该份 PDF。", flush=True)
        return 124
    except OSError as exc:
        print("  [启动失败] 无法运行命令：%s" % exc, flush=True)
        return 1
    print("  " + "-" * 60, flush=True)
    return rc


def do_check(env: dict) -> int:
    print("== 环境自检 ==")
    print("脚本目录：%s" % SCRIPT_DIR)
    print("虚拟环境：%s" % VENV_SCRIPTS)
    kit = locate("mineru-kit", MINERU_KIT)
    cli = locate("mineru", MINERU_CLI)
    print("mineru-kit：%s" % (kit if kit else "未找到"))
    print("mineru：    %s" % (cli if cli else "未找到"))
    if not kit:
        print("\n[失败] 未找到 mineru-kit，请先在 .venv 中安装 MinerU 4.x。")
        return 1
    rc1 = run([str(cli), "version", "--json"] if cli else [str(kit), "--version"], env, 0)
    rc2 = run([str(kit), "hardware", "info", "--json"], env, 0)
    print("\n模型源：MINERU_MODEL_SOURCE=%s" % env.get("MINERU_MODEL_SOURCE"))
    print("配置目录：MINERU_HOME=%s" % env.get("MINERU_HOME", "~/.mineru（默认）"))
    return 0 if rc1 == 0 and rc2 == 0 else 1


def do_download_models(args: argparse.Namespace, env: dict, kit: Path) -> int:
    # Advanced 与 Standard 共用同一套模型；flash 走原生文本提取，无需模型。
    tier = "standard" if args.tier in ("standard", "advanced") else args.tier
    source = (args.source if args.source in ("auto", "huggingface", "modelscope")
              else "modelscope")
    if tier == "flash":
        print("flash 档位使用原生文本提取，无需下载模型。")
        return 0
    print("== 下载 %s 档位所需模型（源：%s）==" % (tier, source))
    print("首次下载可能耗时较长，请保持网络畅通。\n", flush=True)
    rc = run(
        [str(kit), "models", "download", "--tier", tier, "--source", source],
        env, 0,
    )
    if rc != 0:
        print("\n[失败] 模型下载未成功，可检查网络或换用 --source huggingface。")
        return rc
    return run([str(kit), "models", "verify", "--tier", tier], env, 0)


def collect_pdfs(raw: list[str], recursive: bool) -> list[Path]:
    found: list[Path] = []
    for item in raw:
        path = Path(item)
        if path.is_file():
            if path.suffix.lower() == ".pdf":
                found.append(path.resolve())
            else:
                print("[跳过] 不是 PDF 文件：%s" % path)
        elif path.is_dir():
            iterator = path.rglob("*.pdf") if recursive else path.glob("*.pdf")
            found.extend(p.resolve() for p in iterator)
        else:
            matches = glob.glob(item, recursive=recursive)
            pdfs = [Path(m).resolve() for m in matches
                    if Path(m).is_file() and Path(m).suffix.lower() == ".pdf"]
            if pdfs:
                found.extend(pdfs)
            else:
                print("[跳过] 找不到 PDF：%s" % item)
    seen: set[Path] = set()
    result: list[Path] = []
    for p in found:
        if p not in seen:
            seen.add(p)
            result.append(p)
    return result


def safe_stem(name: str) -> str:
    invalid = '<>:"/\\|?*'
    cleaned = "".join("_" if c in invalid else c for c in name).strip().rstrip(".")
    return cleaned or "document"


def parse_cmd(kit: Path, pdf: Path, md: Path, args: argparse.Namespace) -> list[str]:
    cmd = [str(kit), "parse", str(pdf), "-o", str(md), "--tier", args.tier]
    if args.ocr_mode != "auto":
        cmd += ["--ocr-mode", args.ocr_mode]
    if args.pages:
        cmd += ["--pages", args.pages]
    return cmd


def convert(pdfs: list[Path], args: argparse.Namespace, env: dict, kit: Path) -> int:
    out_root = Path(args.output).resolve() if args.output else SCRIPT_DIR / "output"
    out_root.mkdir(parents=True, exist_ok=True)
    print("输出目录：%s" % out_root)
    print("档位：%s ｜ 模型源：%s ｜ 共 %d 份 PDF\n" % (args.tier, args.source, len(pdfs)))

    used: dict[str, int] = {}
    ok: list[tuple[Path, Path]] = []
    failed: list[tuple[Path, int]] = []
    started = time.time()

    for index, pdf in enumerate(pdfs, 1):
        base = safe_stem(pdf.stem)
        count = used.get(base, 0) + 1
        used[base] = count
        name = base if count == 1 else "%s_%d" % (base, count)

        dest_dir = out_root if args.flat else out_root / name
        dest_dir.mkdir(parents=True, exist_ok=True)
        md = dest_dir / (name + ".md")

        print("[%d/%d] %s" % (index, len(pdfs), pdf.name), flush=True)
        t0 = time.time()
        rc = run(parse_cmd(kit, pdf, md, args), env, args.timeout)
        elapsed = time.time() - t0

        if rc == 0 and md.exists() and md.stat().st_size > 0:
            assets = [p.name for p in dest_dir.iterdir() if p.name != md.name]
            print("  [完成] %s（%.1f 秒，%d 字节）" % (md, elapsed, md.stat().st_size))
            if assets:
                print("  同目录资源：%s" % "、".join(assets[:8]) +
                      (" 等" if len(assets) > 8 else ""))
            ok.append((pdf, md))
        else:
            print("  [失败] 退出码 %d，未生成有效 .md" % rc, flush=True)
            failed.append((pdf, rc))

    print("\n== 汇总 ==")
    print("成功 %d 份，失败 %d 份，总耗时 %.1f 秒" %
          (len(ok), len(failed), time.time() - started))
    for pdf, md in ok:
        print("  [OK] %s  ->  %s" % (pdf.name, md))
    if failed:
        for pdf, rc in failed:
            print("  [失败] %s（退出码 %d）" % (pdf.name, rc))
        print("\n排查建议：")
        print("  1. 首次运行需联网下载模型，先执行：pdf2md.bat --download-models")
        print("  2. 下载失败或想先跑通流程，可临时加：--tier flash --ocr-mode txt")
        print("  3. 扫描件请避免使用 --ocr-mode txt；显存不足可加 --device cpu")
        print("  4. 执行 pdf2md.bat --check 查看版本与硬件诊断")
        return 1
    return 0


def main() -> int:
    force_utf8_stdout()
    args = build_parser().parse_args()
    env = base_env(args)

    kit = locate("mineru-kit", MINERU_KIT)
    if not kit:
        print("[失败] 未找到 mineru-kit。请确认 .venv 已安装 MinerU 4.x：")
        print("  %s" % MINERU_KIT)
        print("  安装命令：.venv\\Scripts\\python.exe -m pip install -U \"mineru>=4.0,<5\"")
        return 1

    if args.check:
        return do_check(env)
    if args.download_models:
        return do_download_models(args, env, kit)

    if not args.inputs:
        print("[提示] 未提供 PDF。把 PDF 文件拖到 pdf2md.bat 上，或：")
        print("  python pdf2md.py \"D:\\材料\\合同.pdf\"")
        print("  python pdf2md.py --help  查看全部选项")
        return 2

    pdfs = collect_pdfs(args.inputs, args.recursive)
    if not pdfs:
        print("[失败] 没有找到可转换的 PDF 文件。")
        return 2
    return convert(pdfs, args, env, kit)


if __name__ == "__main__":
    sys.exit(main())
