@echo off
chcp 65001 >nul
title 穗充网联 · 广州公共充电与统一清分平台 Demo
cd /d "%~dp0"
echo ==============================================================
echo   正在启动：穗充网联 · 广州公共充电与统一清分平台 Demo
echo   访问地址：http://127.0.0.1:8765
echo   关闭本窗口即可停止本地演示服务
echo ==============================================================
start /b cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:8765"
python -X utf8 server.py --host 127.0.0.1 --port 8765
pause
