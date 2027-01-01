@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m scroll_annotator %*
) else if exist "C:\ai-model\scroll-tools\env\Scripts\python.exe" (
  "C:\ai-model\scroll-tools\env\Scripts\python.exe" -m scroll_annotator %*
) else (
  py -m scroll_annotator %*
)
pause
