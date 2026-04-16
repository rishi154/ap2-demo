@echo off
echo Starting AP2 Demo...

netstat -ano | findstr :8082 | findstr LISTENING >nul 2>&1
if %errorlevel%==0 (
    echo [1/4] Credential Issuer already running on port 8082 — skipping.
) else (
    echo [1/4] Starting Credential Issuer on port 8082...
    start "Credential Issuer" cmd /k "cd /d c:\work\projects\credential_issuer && python main.py"
    timeout /t 3 /nobreak >nul
)

netstat -ano | findstr :9000 | findstr LISTENING >nul 2>&1
if %errorlevel%==0 (
    echo [2/4] A2A Server already running on port 9000 — skipping.
) else (
    echo [2/4] Starting A2A Server on port 9000...
    start "A2A Server" cmd /k "cd /d c:\work\projects\ap2_a2a_server && python main.py"
    timeout /t 3 /nobreak >nul
)

netstat -ano | findstr :8080 | findstr LISTENING >nul 2>&1
if %errorlevel%==0 (
    echo [3/4] Payment Processor already running on port 8080 — skipping.
) else (
    echo [3/4] Starting Payment Processor on port 8080...
    start "Payment Processor" cmd /k "cd /d c:\work\projects\ap2_payment_processor_complete && python main.py"
    timeout /t 5 /nobreak >nul
)

netstat -ano | findstr :8081 | findstr LISTENING >nul 2>&1
if %errorlevel%==0 (
    echo [4/4] Merchant Server already running on port 8081 — skipping.
) else (
    echo [4/4] Starting Merchant Server on port 8081...
    start "Merchant Server" cmd /k "cd /d c:\work\projects\merchant_server && python main.py"
    timeout /t 3 /nobreak >nul
)

echo Opening browser...
start http://localhost:8080

echo.
echo Demo is running:
echo   Credential Issuer : http://localhost:8082  (bank SD-JWT PaymentCredentials)
echo   Payment Processor : http://localhost:8080  (fraud, payment, mandates)
echo   Merchant Server   : http://localhost:8081  (catalog, checkout sessions)
echo   A2A Server        : http://localhost:9000  (message routing)
echo   API Docs (issuer) : http://localhost:8082/docs
echo   API Docs (proc)   : http://localhost:8080/docs
echo   API Docs (merch)  : http://localhost:8081/docs
echo.
echo Close the four server windows to stop, or run stop.bat.
