@echo off
chcp 65001 >nul
echo ============================================
echo   Zoom Auto Recorder - Build (PyInstaller)
echo ============================================
echo.
echo Usage : build.bat            -> dependances + build
echo          build.bat --no-deps -> build sans reinstallation
echo.
python build.py %*
if errorlevel 1 (
    echo.
    echo ECHEC DU BUILD. Voir le log PyInstaller ci-dessus.
) else (
    echo.
    echo Build OK : dist\ZoomAutoRecorder.exe
)
pause
