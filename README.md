# Recherche_Alternance


RELAIS — Alternances en cybersécurité

Démarrage sous Windows
1. Extrais toute l’archive dans un dossier où tu peux écrire.
2. Vérifie que Python 3 est installé et accessible avec la commande python.
   Version testée : Python 3.14. Aucun module supplémentaire à installer.
3. Double-clique sur Relais.cmd. Garde la fenêtre de commande ouverte.
   Si le navigateur ne s’ouvre pas, va sur http://127.0.0.1:8765/
   Sur macOS ou Linux, lance python3 app.py dans le dossier extrait.

Utilisation
La veille démarre au lancement et se répète toutes les six heures.
Une connexion Internet est nécessaire pour récupérer les offres.
Modifie les critères de recherche dans Mon dossier. Les filtres de la liste
changent uniquement l’affichage. Les favoris restent dans ton navigateur.
Les envois sont désactivés au lancement. Vérifie les annonces et ton dossier
avant de configurer la messagerie et d’activer les envois automatiques.
Seules certaines offres PASS permettent cet envoi. Les autres candidatures
se font sur le site de l’employeur.

Données personnelles
L’application crée le dossier prive dans le dossier extrait. Le profil, les
offres et le CV y sont enregistrés sans chiffrement. Ne partage pas ce dossier.
Le mot de passe SMTP reste en mémoire pendant la session.
Pour reprendre tes données, arrête d’abord l’ancienne instance de Relais, puis
copie son dossier prive à côté de app.py avant le premier lancement.
Une seule instance peut utiliser le port 8765 à la fois.

Fichiers inclus
Relais.cmd   Lanceur Windows
app.py       Serveur local, recherche, suivi et envois
sources.py   Import des offres et contrôle des contrats
index.html   Interface, styles et scripts
