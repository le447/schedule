@echo off
chcp 65001 >nul
title 校园课表服务器

echo.
echo   ╔══════════════════════════════════╗
echo   ║      📅 校园课表 - 手机查看      ║
echo   ╚══════════════════════════════════╝
echo.

cd /d "%~dp0"

REM 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo   [错误] 未找到 Python，请先安装 Python
    pause
    exit /b 1
)

echo   [*] 正在启动服务器...
echo.

REM 杀掉占用 8080 端口的旧进程
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8080.*LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)

REM 用 Python 启动服务器（绑定所有网卡）
python -c "
import socket, http.server, os, webbrowser

os.chdir('pwa')

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
try:
    s.connect(('10.255.255.255', 1))
    ip = s.getsockname()[0]
except:
    ip = '127.0.0.1'
finally:
    s.close()

print(f'   ┌──────────────────────────────────┐')
print(f'   │                                  │')
print(f'   │  👉 手机浏览器打开：             │')
print(f'   │     http://{ip}:8080              │')
print(f'   │                                  │')
print(f'   │  📌 打开后点「添加到主屏幕」     │')
print(f'   │  📌 手机和电脑需连同一个 WiFi    │')
print(f'   │  📌 如弹防火墙提示请点「允许」   │')
print(f'   │                                  │')
print(f'   └──────────────────────────────────┘')
print()
print(f'   按 Ctrl+C 停止服务器')
print()

# 如果防火墙弹窗，用户需要点允许
webbrowser.open(f'http://{ip}:8080')

class Handler(http.server.SimpleHTTPRequestHandler):
    pass

try:
    http.server.HTTPServer(('0.0.0.0', 8080), Handler).serve_forever()
except OSError as e:
    if '10048' in str(e) or 'Address already in use' in str(e):
        print('端口 8080 被占用，请关闭占用的程序后重试')
    else:
        print(f'启动失败: {e}')
    input('按回车退出...')
"

pause
