#!/usr/bin/env python3
"""
青果教务系统 CAS 认证加密模块

DES 加密部分通过调用 Node.js 运行原始教务系统 JS 库来保证 100% 兼容。
MD5、Base64、UTF 转换已在 Python 中验证与 JS 输出一致。

加密流程：
1. password = hex_md5(hex_md5(raw_pwd) + hex_md5(randnumber.lower()))
2. username = base64(utf16to8(username + ";;" + sessionid))
3. params = 参数串用 tempDeskey 进行 DES 加密 → base64
4. token = md5(md5(params) + md5(timestamp))
"""

import hashlib
import base64 as b64
import subprocess
import os
import sys

# ============================================================
# Node.js helper 路径
# ============================================================

_JS_HELPER = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          'js_crypto', 'crypto_helper.js')


def _node(cmd_args: list) -> str:
    """调用 Node.js 加密助手"""
    result = subprocess.run(
        ['node', _JS_HELPER] + cmd_args,
        capture_output=True, text=True, timeout=30,
        cwd=os.path.dirname(_JS_HELPER)
    )
    if result.returncode != 0:
        raise RuntimeError(f"Node.js crypto helper error: {result.stderr.strip()}")
    return result.stdout.strip()


# ============================================================
# MD5 工具函数
# ============================================================

def hex_md5(s: str) -> str:
    """标准 MD5 哈希，返回 32 位小写 hex 字符串"""
    return hashlib.md5(s.encode('utf-8')).hexdigest()


# ============================================================
# UTF-16 → UTF-8 转换（来自 utf.js）
# ============================================================

def utf16to8(s: str) -> str:
    """UTF-16 字符串转 UTF-8 字节序列"""
    out = ""
    for c in s:
        code = ord(c)
        if 0x0001 <= code <= 0x007F:
            out += c
        elif code > 0x07FF:
            out += chr(0xE0 | ((code >> 12) & 0x0F))
            out += chr(0x80 | ((code >> 6) & 0x3F))
            out += chr(0x80 | (code & 0x3F))
        else:
            out += chr(0xC0 | ((code >> 6) & 0x1F))
            out += chr(0x80 | (code & 0x3F))
    return out


def utf8to16(s: str) -> str:
    """UTF-8 字节序列转 UTF-16 字符串"""
    out = ""
    i = 0
    length = len(s)
    while i < length:
        c = ord(s[i])
        i += 1
        if (c >> 4) <= 7:
            out += chr(c)
        elif (c >> 4) == 12 or (c >> 4) == 13:
            char2 = ord(s[i])
            i += 1
            out += chr(((c & 0x1F) << 6) | (char2 & 0x3F))
        elif (c >> 4) == 14:
            char2 = ord(s[i])
            i += 1
            char3 = ord(s[i])
            i += 1
            out += chr(((c & 0x0F) << 12) | ((char2 & 0x3F) << 6) | (char3 & 0x3F))
    return out


# ============================================================
# Base64 编码（来自 base64.js）
# ============================================================

def base64encode(s: str) -> str:
    """Base64 编码（与 JS base64encode 一致：先 UTF16→UTF8，再标准 Base64）"""
    utf8_bytes = utf16to8(s).encode('latin-1')
    return b64.b64encode(utf8_bytes).decode('ascii')


def base64decode(s: str) -> str:
    """Base64 解码"""
    utf8_bytes = b64.b64decode(s)
    return utf8to16(utf8_bytes.decode('latin-1'))


# ============================================================
# DES 加密（通过 Node.js 调用原始 JS）
# ============================================================

def str_enc(data: str, first_key: str = None,
            second_key: str = None, third_key: str = None) -> str:
    """DES 加密，直接调用教务系统的 JS 实现"""
    args = ['strEnc', data]
    if first_key:
        args.append(first_key)
        if second_key:
            args.append(second_key)
            if third_key:
                args.append(third_key)
    return _node(args)


def str_dec(data: str, first_key: str = None,
            second_key: str = None, third_key: str = None) -> str:
    """DES 解密，直接调用教务系统的 JS 实现"""
    args = ['strDec', data]
    if first_key:
        args.append(first_key)
        if second_key:
            args.append(second_key)
            if third_key:
                args.append(third_key)
    return _node(args)


# ============================================================
# 登录加密辅助函数
# ============================================================

def encrypt_password(raw_password: str, randnumber: str) -> str:
    """
    加密密码（对应 JS 中的密码加密逻辑）
    password = hex_md5(hex_md5(raw_password) + hex_md5(randnumber.lower()))
    """
    return _node(['encryptPwd', raw_password, randnumber])


def encode_username(username: str, sessionid: str) -> str:
    """
    编码用户名（对应 JS base64encode(username + ";;" + _sessionid)）
    """
    return _node(['encodeUser', username, sessionid])


def build_params_string(username_encoded: str, password_encrypted: str,
                         randnumber: str, password_policy: str = "1",
                         txt_mm_expression: str = "", txt_mm_length: str = "",
                         txt_mm_userzh: str = "", hid_flag: str = "1",
                         hid_dxyzm: str = "") -> str:
    """
    构建参数查询字符串

    对应 JS：
    p_username = "_u" + randnumber
    p_password = "_p" + randnumber
    params = p_username + "=" + username + "&" + p_password + "=" + password + ...
    """
    p_user = "_u" + randnumber
    p_pwd = "_p" + randnumber

    parts = [
        f"{p_user}={username_encoded}",
        f"{p_pwd}={password_encrypted}",
        f"randnumber={randnumber}",
        f"isPasswordPolicy={password_policy}",
        f"txt_mm_expression={txt_mm_expression}",
        f"txt_mm_length={txt_mm_length}",
        f"txt_mm_userzh={txt_mm_userzh}",
        f"hid_flag={hid_flag}",
        "hidlag=1",
        f"hid_dxyzm={hid_dxyzm}",
    ]
    return "&".join(parts)


def get_enc_params(params_str: str, temp_deskey: str, timestamp: str) -> str:
    """
    对参数串进行加密包装（调用 JS getEncParams）

    1. token = md5(md5(params) + md5(timestamp))
    2. encrypted = base64(DES_encrypt(params, tempDeskey))
    3. return "params=" + encrypted + "&token=" + token + "&timestamp=" + timestamp
    """
    return _node(['encParams', params_str, temp_deskey, timestamp])


# ============================================================
# 测试验证
# ============================================================

if __name__ == "__main__":
    # 测试 MD5（纯 Python）
    assert hex_md5("abc") == "900150983cd24fb0d6963f7d28e17f72", "MD5 test failed"
    print("[OK] MD5 test passed")

    # 测试 UTF16→UTF8 转换
    test_utf8 = utf16to8("abc")
    assert test_utf8 == "abc", f"UTF16->UTF8 basic test failed: {test_utf8!r}"
    print("[OK] UTF16->UTF8 test passed")

    # 测试 Base64
    test_b64 = base64encode("abc")
    assert test_b64 == "YWJj", f"Base64 test failed: {test_b64!r}"
    print("[OK] Base64 test passed")

    # 测试 DES（通过 Node.js）
    key = "test1234"
    data = "hello"
    encrypted = str_enc(data, key)
    decrypted = str_dec(encrypted, key)
    print(f"  DES encrypt('{data}', '{key}') = {encrypted}")
    print(f"  DES decrypt('{encrypted}', '{key}') = {decrypted}")
    assert decrypted == data, f"DES roundtrip failed: {decrypted} != {data}"
    print("[OK] DES roundtrip test passed")

    # 对比 JS 参考值
    assert encrypted == "6D722DC72668127DA0FB6D740A69070C", \
        f"DES output doesn't match JS reference: {encrypted}"
    print("[OK] DES output matches JS reference")

    # 测试密码加密
    pwd = encrypt_password("123456", "abcd")
    assert pwd == "77ecb84c0aa50660efb1311090407132", f"Password encrypt failed: {pwd}"
    print(f"  encrypt_password('123456', 'abcd') = {pwd}")
    print("[OK] Password encrypt test passed")

    # 测试 get_enc_params
    params = "_uabcd=test&_pabcd=pass&randnumber=abcd"
    result = get_enc_params(params, "testkey1", "1234567890")
    print(f"  get_enc_params -> ...{result[-40:]}")

    print("\n[OK] All crypto tests passed!")
