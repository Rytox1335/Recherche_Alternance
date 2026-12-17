@echo off
cd /d "%~dp0"
echo Relais - http://127.0.0.1:8765
echo Gardez cette fenetre ouverte. Fermez-la pour arreter le serveur.
python app.py
