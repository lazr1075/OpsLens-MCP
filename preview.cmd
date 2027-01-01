@echo off
cd /d "%~dp0"
python -B -m opslens_mcp preview
if errorlevel 1 pause
