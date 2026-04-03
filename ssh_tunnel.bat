@echo off
title SSH Tunnel - PostgreSQL & MinIO
echo ========================================
echo   SSH Tunnel to 111.229.21.163
echo   Forwarding ports: 5432, 9000, 9001
echo ========================================
echo.
echo 按 Ctrl+C 或关闭窗口可停止隧道

ssh -N -L 5432:localhost:5432 -L 9000:localhost:9000 -L 9001:localhost:9001 ubuntu@111.229.21.163