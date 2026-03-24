@echo off
echo Starting AP2 Demo...

echo [1/2] Starting A2A Server on port 9000...
start "A2A Server" cmd /k "cd /d c:\work\projects\ap2_a2a_server && python main.py"

echo Waiting for A2A server to initialize...
timeout /t 3 /nobreak >nul

echo [2/2] Starting Payment Processor on port 8000...
start "Payment Processor" cmd /k "cd /d c:\work\projects\ap2_payment_processor_complete && python main.py"

echo Waiting for Payment Processor to initialize...
timeout /t 5 /nobreak >nul

echo Opening browser...
start http://localhost:8080

echo.
echo Demo is running:
echo   Payment Processor: http://localhost:8080
echo   A2A Server:        http://localhost:9000
echo   API Docs:          http://localhost:8080/docs
echo.
echo Close the two server windows to stop.
