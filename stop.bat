@echo off
echo Stopping AP2 Demo...

echo Killing processes on port 8000 (Payment Processor)...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000 ^| findstr LISTENING') do taskkill /PID %%a /F >nul 2>&1

echo Killing processes on port 9000 (A2A Server)...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :9000 ^| findstr LISTENING') do taskkill /PID %%a /F >nul 2>&1

echo Done. All servers stopped.
