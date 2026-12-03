@echo off
setlocal
cd /d "%~dp0"

echo Abrindo o Opera GX na porta 9223.

powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'http://127.0.0.1:9223/json/version' -UseBasicParsing -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
if not errorlevel 1 (
  echo A porta 9223 ja responde. Pode rodar a extracao.
  exit /b 0
)

set "OPERA="
for %%P in (
  "%LOCALAPPDATA%\Programs\Opera GX\opera.exe"
  "%LOCALAPPDATA%\Programs\Opera\opera.exe"
  "%ProgramFiles%\Opera GX\opera.exe"
  "%ProgramFiles(x86)%\Opera GX\opera.exe"
) do (
  if exist "%%~P" (
    set "OPERA=%%~P"
    goto :found
  )
)

echo Nao achei o opera.exe nas pastas padrao do Opera GX.
exit /b 1

:found
echo %OPERA% | find /I "Opera GX" >nul
if not errorlevel 1 (
  set "PROFILE=%APPDATA%\Opera Software\Opera GX Stable"
) else (
  set "PROFILE=%APPDATA%\Opera Software\Opera Stable"
)

tasklist /FI "IMAGENAME eq opera.exe" | find /I "opera.exe" >nul
if not errorlevel 1 (
  echo O Opera esta aberto sem a porta de depuracao. Vou fechar e abrir de novo.
  echo As abas da ultima sessao voltam.
  taskkill /F /IM opera.exe >nul 2>&1
  powershell -NoProfile -Command "Start-Sleep -Seconds 2"
)

start "" "%OPERA%" --remote-debugging-port=9223 --remote-allow-origins=* --user-data-dir="%PROFILE%" --restore-last-session

set /a TRIES=0
:wait
set /a TRIES+=1
powershell -NoProfile -Command "Start-Sleep -Seconds 1; try { Invoke-WebRequest -Uri 'http://127.0.0.1:9223/json/version' -UseBasicParsing -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
if not errorlevel 1 goto :ready
if %TRIES% LSS 20 goto :wait

echo O Opera abriu, mas a porta 9223 nao respondeu.
exit /b 1

:ready
echo Opera na porta 9223. Abra o Manage Express nessa janela e rode o .bat da extracao.
exit /b 0
