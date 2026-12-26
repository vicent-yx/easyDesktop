#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EasyDesktop 打包脚本

用法：
    python build.py --build    # step1 + step2：仅打包主体程序（dist/easyDesktop）
    python build.py --setup    # step1 + step2 + step3：生成安装程序

要求 PyInstaller >= 6.0（本项目使用 6.22.3）。
"""

import argparse
import os
import shutil
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "dist"
MAIN_DIR = DIST_DIR / "easyDesktop"
INTERNAL_DIR = MAIN_DIR / "_internal"
RES_DIR = BASE_DIR / "res"


def check_pyinstaller():
    try:
        ver = version("PyInstaller")
    except PackageNotFoundError:
        raise SystemExit("未找到 PyInstaller，请先安装（要求 6.0 及以上，本项目使用 6.22.3）")
    try:
        major = int(ver.split(".")[0])
    except ValueError:
        raise SystemExit(f"无法解析 PyInstaller 版本：{ver}")
    if major < 6:
        raise SystemExit(f"PyInstaller 版本过低：{ver}，要求 6.0 及以上")
    print(f"[环境] PyInstaller {ver}")


def pyinstaller(*args):
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", *args]
    print("[PyInstaller] " + " ".join(cmd))
    try:
        subprocess.run(cmd, cwd=BASE_DIR, check=True)
    except subprocess.CalledProcessError as e:
        raise SystemExit(f"PyInstaller 执行失败（退出码 {e.returncode}）")


def copy_file(src, dst, overwrite=True):
    if not src.is_file():
        raise SystemExit(f"缺少源文件：{src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and not overwrite:
        return
    shutil.copy2(src, dst)


def merge_dir(src_root, dst_root, overwrite):
    """把 src_root 的内容合并进 dst_root；重复文件按 overwrite 决定是否覆盖。"""
    if not src_root.is_dir():
        raise SystemExit(f"缺少源目录：{src_root}")
    dst_root.mkdir(parents=True, exist_ok=True)
    for src in src_root.rglob("*"):
        rel = src.relative_to(src_root)
        dst = dst_root / rel
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
        elif src.is_file():
            copy_file(src, dst, overwrite)


def step1():
    print("\n=== [step 1] 打包主体程序 ===")
    try:
        shutil.rmtree(MAIN_DIR)
    except:
        pass
    pyinstaller(
        "-w","-i", "favicon.ico", "easyDesktop.py",
        "--add-data", f"ed/Lib/site-packages/pythonnet/runtime{os.pathsep}pythonnet/runtime",
        "--hidden-import", "clr",
        "--hidden-import", "tkinter",
        "--hidden-import", "webview.platforms.win32",
        "--hidden-import", "webview",
    )
    pyinstaller("-w", "exeIconGet.py")
    pyinstaller("-w", "sc.py")


def step2():
    print("\n=== [step 2] 复制资源文件 ===")
    # a. 辅助程序内容并入主体目录，重复文件不覆盖
    merge_dir(DIST_DIR / "exeIconGet", MAIN_DIR, overwrite=False)
    merge_dir(DIST_DIR / "sc", MAIN_DIR, overwrite=False)
    # b. 资源、主题与页面文件放入 _internal，重复文件覆盖
    merge_dir(BASE_DIR / "resources", INTERNAL_DIR / "resources", overwrite=True)
    merge_dir(BASE_DIR / "theme", INTERNAL_DIR / "theme", overwrite=True)
    for name in ("ed_logo.png", "favicon.ico", "easyFileDesk.html"):
        copy_file(BASE_DIR / name, INTERNAL_DIR / name)
    # c. 主体目录再单独放一份 ed_logo.png
    copy_file(BASE_DIR / "ed_logo.png", MAIN_DIR / "ed_logo.png")


def step3():
    print("\n=== [step 3] 打包安装程序 ===")
    if not MAIN_DIR.is_dir():
        raise SystemExit(f"找不到主体程序目录：{MAIN_DIR}，请先执行打包")

    tmp_zip = DIST_DIR / "easyDesktop.zip"
    if tmp_zip.exists():
        tmp_zip.unlink()
    shutil.make_archive(str(tmp_zip.with_suffix("")), "zip", root_dir=MAIN_DIR)

    RES_DIR.mkdir(parents=True, exist_ok=True)
    target_zip = RES_DIR / "easyDesktop.zip"
    if target_zip.exists():
        target_zip.unlink()
    shutil.move(str(tmp_zip), str(target_zip))
    print(f"[step3] 已生成 {target_zip}")

    pyinstaller(
        "-F", "-w", "-i", "favicon.ico",
        "--add-data", f"res{os.pathsep}res",
        "easyDesktop_Installer.py",
    )


def main():
    parser = argparse.ArgumentParser(description="EasyDesktop 打包脚本")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--build", action="store_true", help="执行 step1 + step2，仅打包主体程序")
    group.add_argument("--setup", action="store_true", help="执行全部步骤，生成安装程序")
    args = parser.parse_args()

    check_pyinstaller()
    step1()
    step2()
    if args.setup:
        step3()
    print("\n打包完成：" + ("已生成安装程序" if args.setup else "仅生成主体程序"))


if __name__ == "__main__":
    main()
