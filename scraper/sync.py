#!/usr/bin/env python3
"""GitHub Pages 同步模块 - 将课表数据推送到 GitHub Pages"""

import os
import shutil
import subprocess
from datetime import datetime


def sync_to_github(repo_path: str, json_path: str,
                   remote: str = "origin", branch: str = "main"):
    """
    将课表 JSON 提交并推送到 GitHub Pages 仓库

    Args:
        repo_path: git 仓库本地路径
        json_path: 课表 JSON 文件路径
        remote: 远程仓库名
        branch: 目标分支
    """
    # 确保在仓库中
    if not os.path.isdir(os.path.join(repo_path, '.git')):
        print(f"[SKIP] {repo_path} 不是 git 仓库，跳过 GitHub 同步")
        print(f"  提示: git clone <your-repo> 后即可启用自动同步")
        return False

    # 复制 JSON 到仓库中的 data 目录
    target_dir = os.path.join(repo_path, 'pwa', 'data')
    os.makedirs(target_dir, exist_ok=True)
    target_file = os.path.join(target_dir, 'schedule.json')
    shutil.copy2(json_path, target_file)

    origin_dir = os.getcwd()
    try:
        os.chdir(repo_path)

        # Git add
        subprocess.run(['git', 'add', 'pwa/data/schedule.json'],
                       check=True, capture_output=True)

        # Git commit
        msg = f"Auto-update schedule: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        result = subprocess.run(['git', 'commit', '-m', msg],
                                capture_output=True, text=True)

        if 'nothing to commit' in result.stdout + result.stderr:
            print("  [SKIP] 课表无变化，无需推送")
            return True

        # Git push
        subprocess.run(['git', 'push', remote, branch],
                       check=True, capture_output=True)

        print(f"[OK] 课表已推送到 GitHub Pages ({remote}/{branch})")
        print(f"  手机访问: https://<username>.github.io/<repo>/")
        return True

    except subprocess.CalledProcessError as e:
        print(f"[FAIL] Git 操作失败: {e}")
        if e.stderr:
            print(f"  {e.stderr.decode()}")
        return False
    finally:
        os.chdir(origin_dir)


def check_git_available() -> bool:
    """检查 git 是否可用"""
    try:
        subprocess.run(['git', '--version'], capture_output=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False
