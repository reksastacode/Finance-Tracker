@echo off
py -3.13 main.py %*
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Pastikan Python 3.13 dan PySide6 sudah terpasang.
    pause
)
