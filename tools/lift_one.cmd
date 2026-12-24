@echo off
rem Relance le lift d'un seul module de SSHD (memes parametres que <WORK>\lift_all.cmd)
rem usage : lift_one.cmd <module> <base> <index>     ex. lift_one.cmd sdk 0x7500000000 1
set "PYTHONPATH=<RECOMPIA>\recomp"
set "EXEFS=<DUMP>\exefs"
set "OUT=<WORK>\gen"
set "SITES="
if /i "%1"=="main" set "SITES=--sites <RECOMPIA>\recomp\games\sshd\sites_main.txt"
cd /d <RECOMPIA>\recomp
echo ==== %1 base %2 index %3
if exist "%OUT%\%1" rmdir /s /q "%OUT%\%1"
python -m nxrecomp lift "%EXEFS%\%1" "%OUT%\%1" --game sshd --name %1 --base %2 --index %3 --jobs 12 %SITES% || echo ECHEC %1
