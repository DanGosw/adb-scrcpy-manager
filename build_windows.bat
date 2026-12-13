@echo off
setlocal
cd /d "%~dp0"
where npm >nul 2>nul || (echo [ERROR] Instala Node.js 20 o superior.& exit /b 1)
set "PATH=%USERPROFILE%\.cargo\bin;%ProgramFiles(x86)%\NSIS;%PATH%"
where cargo >nul 2>nul || (echo [ERROR] Instala Rust desde https://rustup.rs& exit /b 1)
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%VSWHERE%" (echo [ERROR] Instala Visual Studio Build Tools con Desktop development with C++.& exit /b 1)
for /f "usebackq tokens=*" %%V in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSINSTALL=%%V"
if not defined VSINSTALL (echo [ERROR] No se encontro el compilador C++ de Visual Studio.& exit /b 1)
call "%VSINSTALL%\Common7\Tools\VsDevCmd.bat" -arch=x64
if errorlevel 1 exit /b 1
if not exist node_modules call npm ci
if errorlevel 1 exit /b 1
call npm run tauri build -- --bundles nsis
if errorlevel 1 exit /b 1
echo Instalador Windows generado en src-tauri\target\release\bundle\nsis
