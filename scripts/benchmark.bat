@echo off
setlocal
cd /d "%~dp0.."

rem runs scripts\paper_benchmark.py with the .venv from run.bat, results go
rem to benchmark-NAME.jsonl in the repo root, NAME defaults to the computer name
rem when the first argument is an option
rem usage: scripts\benchmark.bat ECE-93 --refine 0 --refine 1

set "PYTHON=.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo error: .venv not found, start run.bat once first, it installs everything
    goto fail
)

set "MACHINE=%COMPUTERNAME%"
set "ARGS="
set "FIRST=%~1"
if not defined FIRST goto run
if "%FIRST:~0,1%"=="-" goto collect
set "MACHINE=%FIRST%"
:next
shift
:collect
rem %* ignores shift, so the arguments after the name are collected here
if "%~1"=="" goto run
set ARGS=%ARGS% %1
goto next

:run
"%PYTHON%" scripts\paper_benchmark.py run --machine "%MACHINE%"%ARGS%
if errorlevel 1 goto fail
pause
exit /b 0

:fail
echo.
echo something went wrong, the messages above say what
pause
exit /b 1
