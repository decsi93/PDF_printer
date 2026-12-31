@echo off
setlocal

:: Print every PDF in the folder of this file, one after the other
set "FAILED="
for %%F in ("%~dp0*.pdf") do (
    echo Printing: %%F
    start /min "" /wait "%%F" /p
    if errorlevel 1 set "FAILED=1"
)

if defined FAILED (
    echo At least one PDF could not be opened, or its viewer reported an error.
) else (
    echo All PDFs in "%~dp0" have been sent to the printer.
)
pause
if defined FAILED exit /b 1
