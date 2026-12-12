@echo off

title Tolium Test Server (port 25570)

cd /d "%~dp0"
rem Tolium runs on Java 21+ (not Java 8). Prefer an installed modern JDK, else `java` on PATH.
set "JAVA=java"
if exist "C:\Program Files\Java\jdk-21\bin\java.exe" set "JAVA=C:\Program Files\Java\jdk-21\bin\java.exe"
if exist "C:\Program Files\Eclipse Adoptium\jdk-21\bin\java.exe" set "JAVA=C:\Program Files\Eclipse Adoptium\jdk-21\bin\java.exe"
if exist "C:\Program Files\Java\latest\bin\java.exe" set "JAVA=C:\Program Files\Java\latest\bin\java.exe"
"%JAVA%" -Xms1G -Xmx2G -XX:+UseG1GC -jar tolium.jar nogui
echo.

echo Server stopped. Press any key to close.

pause >nul

