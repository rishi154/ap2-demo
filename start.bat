@echo off
echo Starting AP2 Demo...

echo [1/4] Starting Credential Issuer on port 8082...
start "Credential Issuer" cmd /k "cd /d c:\work\projects\credential_issuer && python main.py"

echo Waiting for Credential Issuer to initialize...
timeout /t 3 /nobreak >nul

echo [2/4] Starting A2A Server on port 9000...
start "A2A Server" cmd /k "cd /d c:\work\projects\ap2_a2a_server && python main.py"

echo Waiting for A2A server to initialize...
timeout /t 3 /nobreak >nul

echo [3/4] Starting Payment Processor on port 8080...
start "Payment Processor" cmd /k "cd /d c:\work\projects\ap2_payment_processor_complete && python main.py"

echo Waiting for Payment Processor to initialize...
timeout /t 5 /nobreak >nul

echo [4/4] Starting Merchant Server on port 8081...
start "Merchant Server" cmd /k "cd /d c:\work\projects\merchant_server && python main.py"

echo Waiting for Merchant Server to initialize...
timeout /t 3 /nobreak >nul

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
