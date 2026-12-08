@echo off
cd /d "%~dp0"
where java >nul 2>nul || (echo Instala JDK 21 y reinicia esta ventana. & pause & exit /b 1)
where gradle >nul 2>nul
if not errorlevel 1 (
  call gradle build
) else (
  powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $p=Join-Path $env:LOCALAPPDATA 'MinimalHudBuild'; New-Item -ItemType Directory -Force $p | Out-Null; $g=Join-Path $p 'gradle-9.2.1'; if (!(Test-Path (Join-Path $g 'bin\gradle.bat'))) { $z=Join-Path $p 'gradle.zip'; Invoke-WebRequest 'https://services.gradle.org/distributions/gradle-9.2.1-bin.zip' -OutFile $z; Expand-Archive $z $p -Force }; & (Join-Path $g 'bin\gradle.bat') build; exit $LASTEXITCODE"
)
if errorlevel 1 (echo Error de compilacion. & pause & exit /b 1)
echo JAR generado en build\libs
explorer "%~dp0build\libs"
pause
