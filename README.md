# Bot d'assistance Undertale Yellow

Bot local pour t'aider à survivre dans **Undertale Yellow** (jeu fan-made, solo). Il fonctionne en lisant l'écran du jeu et en envoyant des touches de clavier — aucune modification du jeu, aucun fichier du jeu touché.

Au lancement, une **fenêtre de contrôle** s'ouvre avec boutons et état en direct : plus besoin du terminal. Le déplacement de l'âme est **fluide** (le bot maintient les touches comme un humain) et il estime lui-même la vitesse de l'âme pour mieux prédire les trajectoires.

**Moteur d'esquive v2** : le bot ne choisit plus juste une direction, il cherche le **point le plus sûr de la boîte de combat** accessible dans son horizon de prédiction (pondéré par le temps d'impact et la taille de chaque projectile), se rapproche des balles bleues, fuit les orange, et augmente sa marge de sécurité quand les HP sont bas. Les frappes sont **anticipées** : le bot estime la vitesse de la barre d'attaque et frappe en tenant compte du délai des touches, pour tomber au centre.

**Version 3** :
- **Réflexes d'urgence** : quand le danger devient critique, le bot allonge son horizon de prédiction (+35 %) pour voir les projectiles plus loin.
- **Auto-soin fiable** : l'objet est sélectionné PUIS confirmé (deux Entrées), plus d'objet choisi sans être utilisé.
- **HUD complet (F9)** : badges de tous les modes, jauge de danger, barre de HP avec %, point de fuite visé (ligne cyan), projectiles colorés par type (bleu/orange/vert/violet), vignette rouge qui pulse quand les HP sont bas, compteur d'images/seconde.
- **Panneau amélioré** : sections Combat / Exploration, état live (exploration / menu / combat, HP, danger), bouton **Aide** avec le guide de démarrage, et **réglages mémorisés** : tes options et ta route sont restaurées au prochain lancement (config.json, clé `last`).

## Modes

| Mode | Touche | Effet |
|---|---|---|
| Esquive automatique | `F8` | Détecte les projectiles dans la boîte de combat et déplace ton âme pour les éviter |
| Aide visuelle | `F9` | Encadre les projectiles (rouge), la boîte de combat (vert) et ton âme (cyan) par-dessus le jeu |
| Assistance combat | `F10` | Frappe automatiquement au bon moment pendant le mini-jeu d'attaque (barre blanche au centre) |
| Avance du texte | `Ctrl` maintenu | Envoie des `Z` pour faire défiler les dialogues vite |
| Dialogue auto | `F11` | Avance les dialogues tout seul, et se met en pause quand le menu de combat (FIGHT/ACT/ITEM/MERCY) est ouvert |
| Mercy auto | `F7` | Navigue jusqu'à MERCY dans le menu de combat et épargne l'ennemi automatiquement |
| Auto-kill | `F6` | Navigue jusqu'à FIGHT, confirme la cible et frappe au centre de la barre tout seul |
| Auto neutre | `F5` | Attaque comme l'auto-kill, mais dès que le nom de l'ennemi passe en jaune (épargnable), il annule, va à MERCY et épargne |
| Auto-soin | `F4` | Utilise le premier objet de l'inventaire quand les HP passent sous le seuil (35 %) |
| Auto-aventure | `F3` | Explore l'overworld, parle aux PNJ, avance les dialogues (expérimental) |
| **FULL AUTO** | `F2` | Active tout d'un coup — esquive + dialogue + aventure + auto-soin + style de combat selon la **route** choisie (Pacifiste / Neutre / Génocide) dans le panneau |
| Arrêt d'urgence | `F12` | Coupe tout le bot instantanément |

Tous ces modes sont aussi activables depuis la fenêtre de contrôle du bot.

## Installation (Windows)

1. Installe [Python 3.10+](https://www.python.org/downloads/) (coche « Add Python to PATH »).
2. Ouvre un invité de commandes **en administrateur** dans le dossier du bot :
   ```
   pip install -r requirements.txt
   ```
3. Lance le jeu, puis le bot :
   ```
   python main.py
   ```

   Une fenêtre « UTY Bot » s'ouvre : active **Esquive automatique** d'un clic (ou avec `F8`). Les boutons **Debug** et **Calibrer** ouvrent les outils correspondants, et **Panique** coupe tout.

Le bot doit être lancé en administrateur pour que les touches soient reçues par le jeu et pour lire la fenêtre.

## Utilisation

- Entre dans un combat, appuie sur `F8` : le bot esquive tout seul pendant les phases de tir.
- Appuie sur `F9` si tu veux voir ce que le bot détecte (très utile pour vérifier que tout est bien reconnu).
- Pour l'assistance d'attaque, lance d'abord la calibration **pendant un combat, au moment du mini-jeu d'attaque** :
  ```
  python main.py --calibrate
  ```
  Sélectionne à la souris la zone où la ligne blanche doit être frappée, puis appuie sur `Entrée`. Ensuite, `F10` activera l'auto-frappe.
- Les choix d'histoire (FIGHT / ACT / ITEM / MERCY) restent **manuels** : le bot ne confirme jamais à ta place, pour ne pas casser une route pacifiste. Le mode Dialogue auto s'arrête d'ailleurs automatiquement quand ce menu apparaît. Attention : il peut confirmer un menu de type Oui/Non dans les dialogues — désactive-le (`F11`) avant un choix important.

## Auto-aventure (`F3`, expérimental)

Option à part pour laisser le bot explorer l'overworld tout seul :

- Il **marche** en changeant de direction régulièrement, et si rien ne bouge à l'écran pendant 1,2 s (mur, obstacle), il essaie une autre direction
- Il **parle aux PNJ** et fait défiler tous les dialogues (Entrée)
- Dès qu'un combat démarre, il lâche les flèches et laisse tes modes de combat (esquive, mercy/kill/neutre) prendre le relais

**Limites honnêtes** : il ne connaît pas la carte ni les énigmes — il peut tourner en rond, se bloquer ou valider un choix de dialogue à ta place. Surveille-le et garde `F12` sous la main. Combine-le avec esquive + dialogue auto + un style de combat pour une partie entièrement automatisée.

## Mode FULL AUTO (`F2`) — le jeu tout seul

Une seule touche active **tout le bot selon la route choisie** dans le panneau (boutons radio *Pacifiste / Neutre / Génocide*, ou la case « 🤖 FULL AUTO ») :

| Route | Ce que le bot fait tout seul |
|---|---|
| **Pacifiste** | Esquive + dialogue auto + aventure + auto-soin + **Mercy auto** (épargne tout le monde) |
| **Neutre** | Esquive + dialogue auto + aventure + auto-soin + **Auto neutre** (attaque, puis épargne dès que le nom est jaune) |
| **Génocide** | Esquive + dialogue auto + aventure + auto-soin + **Auto-kill** (frappe au centre à chaque tour) |

Utilisation : lance le bot, choisis ta route dans le panneau, clique sur la fenêtre du jeu pour lui donner le focus, puis appuie sur `F2`. Le panneau montre toutes les options s'allumer en même temps. `F2` à nouveau ou `F12` pour tout couper.

**Limites honnêtes** : les énigmes ne sont pas résolues, les mini-jeux spéciaux (mélange des tasses des Shufflers, phase rythme d'El Bailador) ne sont pas automatisés — les profils de boss dans `bosses.json` règlent l'esquive, et pour El Bailador le jeu propose l'option **Auto-Rhythm** intégrée. Les choix de dialogue importants (ex. tuer ou épargner à la fin d'un combat) peuvent être confirmés par le spam d'Entrée : surveille les scènes clés et garde `F12` sous la main.

## Mode full auto (pacifiste)

Active **Esquive automatique + Dialogue auto + Mercy auto** : les combats se jouent entièrement tout seuls — le bot esquive les attaques, fait avancer les dialogues, sélectionne MERCY et épargne l'ennemi. Tu n'as plus qu'à regarder (et à gérer l'exploration et les objets).

## Mode full auto (génocide)

Active **Esquive automatique + Dialogue auto + Auto-kill** : le bot choisit FIGHT, confirme la cible et frappe au centre de la barre à chaque tour. N'active pas Mercy auto en même temps — choisis un des deux styles de combat.

## Mode full auto (neutre)

Active **Esquive automatique + Dialogue auto + Auto neutre** : le bot attaque les ennemis, mais dès que leur nom passe en jaune dans la liste de cible (signe qu'ils sont épargnables), il annule avec X, va jusqu'à MERCY et les épargne. C'est le comportement typique d'une route neutre. Nécessite que **Dialogue auto** soit activé pour confirmer l'épargne.

## Réglages (`config.json`)

- `window_title` : titre de la fenêtre du jeu (par défaut `UNDERTALE YELLOW`).
- `vision.bullet_white_min` : seuil de blanc pour les projectiles — baisse-le si certains projectiles ne sont pas détectés.
- `vision.soul_hsv_ranges` : couleurs de l'âme reconnues (rouge et jaune par défaut). Ajoute une plage si ton âme est d'une autre couleur (bleu, vert...).
- `dodge.soul_speed_px_s` : vitesse de déplacement de l'âme en pixels/seconde — augmente-la si le bot bouge trop lentement.
- `dodge.step_ms` / `dodge.cooldown_ms` : durée et fréquence des pressions de touches.
- `keys` : raccourcis personalisables.

## Dépannage

### Rien ne se passe / détection ratée ? Mode debug

Lance le bot en mode debug **pendant un combat** :

```
python main.py --debug
```

Une fenêtre « Bot debug » s'ouvre et montre **ce que le bot voit réellement** : boîte de combat en vert, projectiles en rouge (avec leur trajectoire), âme en jaune. Une ligne d'état indique si chaque élément est détecté.

- Si la fenêtre debug est **noire** : le jeu tourne en plein écran exclusif. Passe le jeu en **mode fenêtré** (Options du jeu) et relance.
- Si rien n'est détecté : appuie sur `s` dans la fenêtre debug (une image est sauvegardée dans `debug_frames/`) et envoie-la pour ajuster les seuils.
- `Échap` quitte le mode debug.

### Le bot ne trouve pas le jeu

Le bot cherche maintenant le jeu **automatiquement** : d'abord par le titre de la fenêtre, puis par le **nom du programme** (ex. `UNDERTALE YELLOW.exe`). Pour voir la liste de tes fenêtres avec leur programme :

```
python main.py --list-windows
```

Copie le titre exact du jeu dans `window_title`, ou le nom du programme dans `window_exe` (config.json), et relance.
- **Le bot esquive n'importe comment** : appuie sur `F9` pour l'aide visuelle ; si la boîte verte est mal placée, ajuste `vision.box_white_min`.
- **L'âme n'est pas détectée** : le mode `F9` montre si le cercle apparaît ; le bot a maintenant un mode de secours qui détecte l'âme quelle que soit sa couleur (`soul_fallback` dans config.json).
- **Le jeu ignore les touches** : lance le bot en administrateur, et **clique sur la fenêtre du jeu** pour qu'elle ait le focus avant d'activer `F8`.
- **Les cadres sont décalés par rapport au jeu** : c'était un problème d'échelle Windows (DPI) — corrigé automatiquement dans la dernière version, re-télécharge le ZIP.

## Avertissement

Outil à usage personnel et local, pour un jeu solo. Utilise-le de manière responsable : Les sauvegardes du jeu peuvent enregistrer un état mi-automatisé, garde toujours `F12` sous la main.
