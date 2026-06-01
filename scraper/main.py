#!/usr/bin/env python3
"""
青果教务系统课表抓取工具 — 主入口

用法:
  python main.py --once          单次抓取课表
  python main.py --daemon        定时模式，每6小时抓取一次
  python main.py --config <path> 指定配置文件路径

配置文件: config.yaml（从 config.example.yaml 复制并修改）
"""

import sys
import os
import argparse
import yaml

# 确保能找到同目录模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from auth import AuthSession
from parser import parse_schedule, save_schedule
from sync import sync_to_github

# 默认配置路径
DEFAULT_CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.yaml')


def load_config(config_path: str) -> dict:
    """加载配置文件"""
    if not os.path.exists(config_path):
        print(f"[ERROR] 配置文件不存在: {config_path}")
        print(f"  请复制 config.example.yaml 为 config.yaml 并填入您的信息")
        sys.exit(1)

    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def scrape_schedule(config: dict) -> bool:
    """
    抓取课表的完整流程

    Returns:
        True 表示成功
    """
    auth_cfg = config['auth']
    output_cfg = config.get('output', {})
    github_cfg = config.get('github', {})

    # 1. 登录
    print("\n" + "=" * 50)
    print("  校园课表抓取工具")
    print("=" * 50)

    session = AuthSession(
        base_url=auth_cfg['base_url'],
        username=auth_cfg['username'],
        password=auth_cfg['password'],
    )

    try:
        if not session.login():
            print("[FAIL] 登录失败，请检查账号密码")
            return False
    except Exception as e:
        print(f"[FAIL] 登录异常: {e}")
        return False

    # 2. 获取课表页面（需要 Referer）
    print("\n[*] 获取课表数据...")
    import base64 as b64

    # Step 2a: 获取课表外壳页面，提取学生ID和学期信息
    session.session.headers['Referer'] = f"{auth_cfg['base_url']}/frame/homes.action"
    shell_resp = session.get("/student/xkjg.wdkb.jsp", timeout=15)
    if shell_resp.status_code != 200:
        print(f"[FAIL] 无法访问课表页面: HTTP {shell_resp.status_code}")
        return False

    # 提取学生ID
    import re
    xh_match = re.search(r'id="xh"[^>]*value="([^"]+)"', shell_resp.text)
    if xh_match:
        student_id = xh_match.group(1)
        print(f"  学生ID: {student_id}")
    else:
        print("[FAIL] 无法提取学生ID")
        return False

    # 提取学期信息
    xn = config.get('xn', '2025')
    xq = config.get('xq', '1')

    # Step 2b: 获取课表数据（内嵌 iframe）
    params_str = f"xn={xn}&xq={xq}&xh={student_id}"
    encoded_params = b64.b64encode(params_str.encode()).decode()
    schedule_url = f"/student/wsxk.xskcb10319.jsp?params={encoded_params}"

    resp = session.get(schedule_url, timeout=15)
    if resp.status_code != 200 or len(resp.text) < 500:
        print(f"[FAIL] 获取课表数据失败: HTTP {resp.status_code}, {len(resp.text)} bytes")
        return False

    html = resp.text
    print(f"  成功获取课表数据 ({len(html)} bytes)")

    # 3. 解析课表
    print("\n[*] 解析课表数据...")
    schedule = parse_schedule(
        html,
        semester=config.get('semester', ''),
        student_name=config.get('student_name', ''),
        week_start=config.get('week_start', ''),
    )

    # 4. 保存到本地
    output_path = output_cfg.get('json_path', '../pwa/data/schedule.json')
    # 处理相对路径
    if not os.path.isabs(output_path):
        output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   output_path)
    output_path = os.path.normpath(output_path)
    save_schedule(schedule, output_path)

    # 5. 同步到 GitHub Pages（可选）
    if github_cfg.get('enabled', False):
        print("\n[*] 同步到 GitHub Pages...")
        repo_path = github_cfg.get('repo_path', '../')
        if not os.path.isabs(repo_path):
            repo_path = os.path.normpath(os.path.join(
                os.path.dirname(os.path.abspath(__file__)), repo_path))
        sync_to_github(
            repo_path=repo_path,
            json_path=output_path,
            remote=github_cfg.get('remote', 'origin'),
            branch=github_cfg.get('branch', 'main'),
        )

    print("\n" + "=" * 50)
    print("  [OK] 课表抓取完成!")
    print(f"  数据文件: {output_path}")
    print("=" * 50)
    return True


def run_daemon(config: dict, interval_hours: int = 6):
    """定时运行模式"""
    import time
    import schedule

    print(f"[*] 定时模式启动，每 {interval_hours} 小时抓取一次")
    print(f"  按 Ctrl+C 停止")

    scrape_schedule(config)  # 立即执行一次

    schedule.every(interval_hours).hours.do(scrape_schedule, config)

    try:
        while True:
            schedule.run_pending()
            time.sleep(60)
    except KeyboardInterrupt:
        print("\n[*] 定时模式已停止")


def main():
    parser = argparse.ArgumentParser(
        description='青果教务系统课表抓取工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py --once              单次抓取
  python main.py --daemon            每6小时自动抓取
  python main.py --config mycfg.yaml 使用指定配置
        """
    )
    parser.add_argument('--once', action='store_true', help='单次抓取课表')
    parser.add_argument('--daemon', action='store_true', help='定时模式（每6小时）')
    parser.add_argument('--interval', type=int, default=6, help='定时间隔（小时），默认6')
    parser.add_argument('--config', type=str, default=DEFAULT_CONFIG,
                        help=f'配置文件路径（默认: config.yaml）')

    args = parser.parse_args()

    # 默认行为：没有参数时执行单次抓取
    if not args.once and not args.daemon:
        args.once = True

    config = load_config(args.config)

    if args.daemon:
        run_daemon(config, args.interval)
    else:
        success = scrape_schedule(config)
        sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
