@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "runtime\pythonw.exe" goto bad
if not exist "gui.py" goto bad
start "" "runtime\pythonw.exe" -X utf8 -B gui.py
exit /b
:bad
if exist message.txt (type message.txt) else (echo Please extract all files from the ZIP first.)
echo.
pause
