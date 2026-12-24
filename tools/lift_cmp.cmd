@echo off
rem Traduit un module dans un dossier temporaire et le compare au code genere actuel (gen\<module>).
rem usage : lift_cmp.cmd <module> <base> <index>
set "PYTHONPATH=<RECOMPIA>\recomp"
set "EXEFS=<DUMP>\exefs"
set "TMPOUT=<WORK>\gen_cmp"
cd /d <RECOMPIA>\recomp
if exist "%TMPOUT%\%1" rmdir /s /q "%TMPOUT%\%1"
python -m nxrecomp lift "%EXEFS%\%1" "%TMPOUT%\%1" --game sshd --name %1 --base %2 --index %3 --jobs 12 || echo ECHEC %1
python -c "import filecmp,os,sys;a,b=sys.argv[1],sys.argv[2];fs=sorted(set(os.listdir(a))|set(os.listdir(b)));d=[f for f in fs if not(os.path.exists(os.path.join(a,f)) and os.path.exists(os.path.join(b,f)) and filecmp.cmp(os.path.join(a,f),os.path.join(b,f),shallow=False))];print('%%s: %%d fichiers differents sur %%d'%%(sys.argv[3],len(d),len(fs)));print(' '.join(d[:20]))" "<WORK>\gen\%1" "%TMPOUT%\%1" %1
