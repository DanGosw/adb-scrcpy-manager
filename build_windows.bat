@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "PY="
where py >nul 2>nul
if not errorlevel 1 (
  py -3 --version >nul 2>nul
  if not errorlevel 1 set "PY=py -3"
)

if not defined PY (
  for /f "delims=" %%P in ('where.exe python 2^>nul') do (
    echo %%P | findstr /i "WindowsApps" >nul
    if errorlevel 1 if not defined PY set PY="%%P"
  )
)

if not defined PY (
  for /d %%D in ("%LocalAppData%\Python\pythoncore-*-64") do (
    if exist "%%~fD\python.exe" set PY="%%~fD\python.exe"
  )
)

if not defined PY set "PY=python"
echo [INFO] Python: %PY%
%PY% --version
if errorlevel 1 goto :error

if not exist "tools\adb.exe" (
  echo [WARN] No se encontro tools\adb.exe
)
if not exist "tools\scrcpy.exe" (
  echo [WARN] No se encontro tools\scrcpy.exe
)

%PY% -c "import customtkinter" >nul 2>nul
if errorlevel 1 (
  %PY% -m pip install -r requirements.txt pyinstaller
  if errorlevel 1 goto :error
)
%PY% -m PyInstaller --version >nul 2>nul
if errorlevel 1 (
  %PY% -m pip install -r requirements.txt pyinstaller
  if errorlevel 1 goto :error
)

set "DIST_DIR=dist\build-%RANDOM%-%RANDOM%"
%PY% -m PyInstaller --noconfirm --clean --distpath "%DIST_DIR%" ADBWirelessManager.spec
if errorlevel 1 goto :error

if exist tools (
  if exist "%DIST_DIR%\ADBWirelessManager\tools" rmdir /s /q "%DIST_DIR%\ADBWirelessManager\tools"
  mkdir "%DIST_DIR%\ADBWirelessManager\tools"
  xcopy "tools\*" "%DIST_DIR%\ADBWirelessManager\tools\" /E /I /Y >nul
) else (
  echo [WARN] La carpeta tools no existe. La aplicacion necesitara adb y scrcpy en el PATH.
)

if exist "README.md" copy /Y "README.md" "%DIST_DIR%\ADBWirelessManager\README.md" >nul
if exist "WINDOWS_BUILD.md" copy /Y "WINDOWS_BUILD.md" "%DIST_DIR%\ADBWirelessManager\WINDOWS_BUILD.md" >nul

echo.
echo Build completado: %DIST_DIR%\ADBWirelessManager\ADBWirelessManager.exe
echo La carpeta tools se copia junto al ejecutable para mantener la distribucion portable.
pause
exit /b 0

:error
echo.
echo Build fallido. Revisa los mensajes anteriores.
pause
exit /b 1
