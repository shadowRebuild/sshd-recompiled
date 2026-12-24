@echo off
rem Lance sshd.exe depuis <WORK>\run
rem usage : run_sshd.cmd <window|null> <secondes> <fichier log>
cd /d <WORK>\run
if not exist shots mkdir shots
set "INI=%~4"
if "%INI%"=="" set "INI=sshd.ini"
<WORK>\build\sshd.exe --exefs "<DUMP>\exefs" --romfs "<DUMP>\romfs" --ini "%INI%" --gfx %1 --max-seconds %2 --log %3
echo code de sortie du jeu : %ERRORLEVEL%
