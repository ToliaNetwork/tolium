@echo off
title Tolium Test Server (port 25570)
cd /d "%~dp0"
java -Xms1G -Xmx2G -XX:+UseG1GC -jar tolium.jar nogui
echo.
echo Server stopped. Press any key to close.
pause >nul
