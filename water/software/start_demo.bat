@echo off
REM Starts the simulator, controller and HMI in three windows, then opens the screen.
cd /d "%~dp0"
start "Water sim (field I/O)" cmd /k python process_sim.py
timeout /t 2 /nobreak >nul
start "Water controller (PLC)" cmd /k python controller.py --log-file controller_events.log
timeout /t 2 /nobreak >nul
start "Water HMI" cmd /k python hmi.py
timeout /t 2 /nobreak >nul
start "" http://127.0.0.1:8080
