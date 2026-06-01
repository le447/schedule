#!/usr/bin/env python3
"""验证码识别模块 - ddddocr 自动识别 + 人工输入回退"""

import os
import sys

# ddddocr 可能导入较慢，做延迟导入
_ocr = None


def _get_ocr():
    global _ocr
    if _ocr is None:
        try:
            import ddddocr
            _ocr = ddddocr.DdddOcr(show_ad=False)
        except ImportError:
            print("[WARNING] ddddocr 未安装，将使用人工输入模式")
            print("  安装命令: pip install ddddocr")
            _ocr = False
    return _ocr


def solve_captcha(image_bytes: bytes) -> str:
    """
    自动识别验证码

    Args:
        image_bytes: 验证码图片的字节数据

    Returns:
        识别结果字符串，失败返回空字符串
    """
    ocr = _get_ocr()
    if not ocr:
        return ""

    try:
        result = ocr.classification(image_bytes)
        # 清洗结果：通常验证码为 4 位字母数字
        result = ''.join(c for c in result if c.isalnum())
        return result
    except Exception as e:
        print(f"  [OCR error: {e}]")
        return ""


def manual_captcha(image_bytes: bytes = None, image_path: str = None) -> str:
    """
    人工输入验证码 - 在 Windows 上打开图片，用户输入后返回

    Args:
        image_bytes: 验证码图片的字节数据（用于保存临时文件）
        image_path: 已有图片路径

    Returns:
        用户输入的验证码
    """
    if image_bytes and not image_path:
        debug_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 'data', 'captcha_debug')
        os.makedirs(debug_dir, exist_ok=True)
        image_path = os.path.join(debug_dir, 'captcha.png')
        with open(image_path, 'wb') as f:
            f.write(image_bytes)

    if image_path:
        print(f"\n  验证码图片已保存到: {image_path}")
        # Windows: 打开图片
        if sys.platform == 'win32':
            os.startfile(image_path)

    code = input("  请输入验证码（4位字母数字）: ").strip()
    return code


def get_captcha(image_bytes: bytes) -> str:
    """
    获取验证码：先尝试 OCR，失败则退到人工输入

    Args:
        image_bytes: 验证码图片字节

    Returns:
        验证码字符串
    """
    # 先尝试 OCR
    result = solve_captcha(image_bytes)
    if result and len(result) == 4:
        print(f"  [OCR] 自动识别验证码: {result}")
        return result

    if result:
        print(f"  [OCR] 识别结果: {result}（置信度不足，切换人工输入）")

    # 人工输入
    return manual_captcha(image_bytes)
