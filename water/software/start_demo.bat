@echo off
REM Starts the simulator, the three emulated CLICK PLCs (ladder in plc\click) and the HMI
REM in three windows, then opens the operator screen.
REM With the real PLC-100, start only the HMI:  python hmi.py --plc 172.16.3.50 --plc-port 502
cd /d "%~dp0"
start "Water sim (field I/O)" cmd /k python process_sim.py
timeout /t 2 /nobreak >nul
start "CLICK PLCs (emulated)" cmd /k python clickplc.py
timeout /t 3 /nobreak >nul
start "Water HMI" cmd /k python hmi.py
timeout /t 3 /nobreak >nul
start "" http://127.0.0.1:8080
