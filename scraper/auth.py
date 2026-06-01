#!/usr/bin/env python3
"""
青果教务系统 CAS 认证模块

登录流程：
1. GET /cas/login.action → 获取 _sessionid，验证 Cookie
2. 判断是否需要验证码（yzmbt 变量）
3. 如需验证码：GET /cas/genValidateCode → OCR 识别
4. 获取 tempDeskey: GET /frame/homepage?method=getTempDeskey
5. 获取 timestamp: GET /frame/homepage?method=getTempNowtime
6. POST /cas/logon.action → 提交加密后的认证参数
7. 跟随重定向 → 登录成功
"""

import re
import time
import pickle
import os
import requests
from bs4 import BeautifulSoup

from crypto_utils import (
    encrypt_password, encode_username, build_params_string,
    get_enc_params
)
from captcha import get_captcha

# 数据目录
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
os.makedirs(DATA_DIR, exist_ok=True)
SESSION_FILE = os.path.join(DATA_DIR, 'session.pkl')


class AuthSession:
    """教务系统认证会话"""

    def __init__(self, base_url: str, username: str, password: str):
        self.base_url = base_url.rstrip('/')
        self.username = username
        self.password = password
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                          'AppleWebKit/537.36 (KHTML, like Gecko) '
                          'Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;'
                      'q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        })
        self._sessionid = ""
        self._ssessionid = ""
        self._logged_in = False

    # ============================================================
    # Session 持久化
    # ============================================================

    def save_session(self):
        """保存会话 Cookie 到文件"""
        with open(SESSION_FILE, 'wb') as f:
            pickle.dump({
                'cookies': self.session.cookies,
                'sessionid': self._sessionid,
                'ssessionid': self._ssessionid,
            }, f)

    def load_session(self) -> bool:
        """从文件加载会话 Cookie"""
        if not os.path.exists(SESSION_FILE):
            return False
        try:
            with open(SESSION_FILE, 'rb') as f:
                data = pickle.load(f)
            self.session.cookies.update(data['cookies'])
            self._sessionid = data.get('sessionid', '')
            self._ssessionid = data.get('ssessionid', '')
            return True
        except Exception:
            return False

    # ============================================================
    # 登录流程
    # ============================================================

    def login(self) -> bool:
        """
        执行完整登录流程

        Returns:
            True 表示登录成功
        """
        # Step 1: 尝试加载已有会话
        if self.load_session():
            print("[*] 检测到已保存的会话，验证是否有效...")
            if self._check_login():
                print("[OK] 会话有效，无需重新登录")
                self._logged_in = True
                return True
            else:
                print("[*] 会话已过期，重新登录...")

        # Step 2: 获取登录页面
        print("[*] 获取登录页面...")
        login_url = f"{self.base_url}/cas/login.action"
        resp = self.session.get(login_url, timeout=15)

        # 解析页面提取必要参数
        self._parse_login_page(resp.text)

        # Step 3: 获取验证码（初始可能不需要，但保险起见获取）
        print("[*] 获取验证码...")
        captcha_code = self._get_and_solve_captcha()

        # Step 4: 构建登录参数
        encrypted_pwd = encrypt_password(self.password, captcha_code)
        encoded_user = encode_username(self.username, self._sessionid)
        params_str = build_params_string(
            encoded_user, encrypted_pwd, captcha_code,
            hid_flag="1"
        )

        # Step 5: 获取加密所需的 tempDeskey 和 timestamp
        temp_deskey = self._get_temp_deskey()
        timestamp = self._get_temp_nowtime()

        # Step 6: 加密参数
        enc_params = get_enc_params(params_str, temp_deskey, timestamp)

        # 添加 deskey 和 ssessionid
        enc_params += f"&deskey={temp_deskey}&ssessionid={self._ssessionid}"

        # Step 7: 提交登录
        print("[*] 提交登录...")
        logon_url = f"{self.base_url}/cas/logon.action"
        resp = self.session.post(
            logon_url,
            data=enc_params,
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            allow_redirects=False,
            timeout=15
        )

        # Step 8: 检查登录结果
        return self._handle_login_response(resp)

    def _parse_login_page(self, html: str):
        """解析登录页面，提取 sessionid 等"""
        # 提取 _sessionid
        match = re.search(r'var\s+_sessionid\s*=\s*"([^"]+)"', html)
        if match:
            self._sessionid = match.group(1)

        # 提取 _ssessionid
        match = re.search(r'var\s+_ssessionid\s*=\s*"([^"]+)"', html)
        if match:
            self._ssessionid = match.group(1)

        # 提取 yzmbt（是否需要验证码标志）
        match = re.search(r'var\s+yzmbt\s*=\s*"(\d)"', html)
        self._need_captcha = match and match.group(1) == "1"

        # 提取 schoolcode
        match = re.search(r'var\s+schoolcode\s*=\s*"(\d+)"', html)
        if match:
            self.schoolcode = match.group(1)

        print(f"  sessionid: {self._sessionid[:16]}...")
        print(f"  need_captcha: {self._need_captcha}")

    def _get_and_solve_captcha(self) -> str:
        """获取验证码图片并识别"""
        captcha_url = f"{self.base_url}/cas/genValidateCode"
        # 添加随机参数防止缓存
        import random
        captcha_url += f"?v={random.randint(1, 1000000)}"

        try:
            resp = self.session.get(captcha_url, timeout=10)
            if resp.status_code == 200 and len(resp.content) > 100:
                return get_captcha(resp.content)
        except Exception as e:
            print(f"  [WARNING] 验证码获取失败: {e}")

        # 如果获取失败但有 hid_flag=1，可能不需要验证码
        return ""

    def _get_temp_deskey(self) -> str:
        """获取临时 DES 密钥"""
        url = f"{self.base_url}/frame/homepage?method=getTempDeskey"
        try:
            resp = self.session.get(url, timeout=10)
            return resp.text.strip()
        except Exception:
            return ""

    def _get_temp_nowtime(self) -> str:
        """获取服务器时间戳"""
        url = f"{self.base_url}/frame/homepage?method=getTempNowtime"
        try:
            resp = self.session.get(url, timeout=10)
            return resp.text.strip()
        except Exception:
            return str(int(time.time() * 1000))

    def _handle_login_response(self, resp) -> bool:
        """处理登录响应"""
        import json

        # 如果返回 JSON
        content_type = resp.headers.get('Content-Type', '')
        if 'json' in content_type or resp.text.strip().startswith('{'):
            try:
                data = json.loads(resp.text)
                status = data.get('status', '')
                message = data.get('message', '')

                if status == '200':
                    print("[OK] 登录成功!")
                    self._follow_redirect(data)
                    self._logged_in = True
                    self.save_session()
                    return True
                else:
                    print(f"[FAIL] 登录失败: {message} (status={status})")
                    return False
            except json.JSONDecodeError:
                pass

        # 如果返回 302 重定向
        if resp.status_code in (301, 302):
            redirect_url = resp.headers.get('Location', '')
            print(f"[*] 重定向到: {redirect_url}")
            # 跟随重定向
            self.session.get(
                redirect_url if redirect_url.startswith('http')
                else f"{self.base_url}{redirect_url}",
                timeout=15
            )
            self._logged_in = True
            self.save_session()
            print("[OK] 登录成功!")
            return True

        # 401 可能需要验证码
        if resp.status_code == 401:
            print("[FAIL] 需要重新输入验证码")

        print(f"[FAIL] 登录失败: HTTP {resp.status_code}")
        return False

    def _follow_redirect(self, data: dict):
        """跟随登录成功后的重定向"""
        result = data.get('result', '')
        if result:
            try:
                self.session.get(result, timeout=15)
            except Exception:
                pass

    def _check_login(self) -> bool:
        """检查当前会话是否有效（访问需要登录的页面）"""
        # 尝试访问课表页面或其他需要认证的页面
        test_url = f"{self.base_url}/student/courseTable"
        try:
            resp = self.session.get(test_url, timeout=10, allow_redirects=False)
            # 如果没被重定向到登录页，说明会话有效
            if resp.status_code == 200 and 'login' not in resp.text.lower()[:500]:
                return True
        except Exception:
            pass
        return False

    def get(self, url: str, **kwargs) -> requests.Response:
        """带认证的 GET 请求"""
        if not self._logged_in:
            raise RuntimeError("未登录，请先调用 login()")
        if not url.startswith('http'):
            url = f"{self.base_url}{url}"
        return self.session.get(url, **kwargs)

    def post(self, url: str, **kwargs) -> requests.Response:
        """带认证的 POST 请求"""
        if not self._logged_in:
            raise RuntimeError("未登录，请先调用 login()")
        if not url.startswith('http'):
            url = f"{self.base_url}{url}"
        return self.session.post(url, **kwargs)
