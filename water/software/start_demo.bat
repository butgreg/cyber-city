@echo off
REM Starts the three-RTU simulator, the soft PLC (runs plc\water_station.st) and the HMI
REM in three windows, then opens the operator screen.
REM With a real OpenPLC Runtime on the Pi, start only the HMI:  python hmi.py --plc 172.16.3.50 --plc-port 502
cd /d "%~dp0"
start "Water sim (3 RTUs)" cmd /k python process_sim.py
timeout /t 2 /nobreak >nul
start "Soft PLC (water_station.st)" cmd /k python softplc.py
timeout /t 3 /nobreak >nul
start "Water HMI" cmd /k python hmi.py
timeout /t 3 /nobreak >nul
start "" http://127.0.0.1:8080
