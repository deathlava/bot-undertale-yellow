# Bot d'assistance Undertale Yellow

Bot local pour t'aider à survivre dans **Undertale Yellow** (jeu fan-made, solo). Il fonctionne en lisant l'écran du jeu et en envoyant des touches de clavier — aucune modification du jeu, aucun fichier du jeu touché.

## Modes

| Mode | Touche | Effet |
|---|---|---|
| Esquive automatique | `F8` | Détecte les projectiles dans la boîte de combat et déplace ton âme pour les éviter |
| Aide visuelle | `F9` | Encadre les projectiles (rouge), la boîte de combat (vert) et ton âme (cyan) par-dessus le jeu |
| Assistance combat | `F10` | Frappe automatiquement au bon moment pendant le mini-jeu d'attaque (barre blanche au centre) |
| Avance du texte | `Ctrl` maintenu | Envoie des `Z` pour faire défiler les dialogues vite |
| Arrêt d'urgence | `F12` | Coupe tout le bot instantanément |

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

Le bot doit être lancé en administrateur pour que les touches soient reçues par le jeu et pour lire la fenêtre.

## Utilisation

- Entre dans un combat, appuie sur `F8` : le bot esquive tout seul pendant les phases de tir.
- Appuie sur `F9` si tu veux voir ce que le bot détecte (très utile pour vérifier que tout est bien reconnu).
- Pour l'assistance d'attaque, lance d'abord la calibration **pendant un combat, au moment du mini-jeu d'attaque** :
  ```
  python main.py --calibrate
  ```
  Sélectionne à la souris la zone où la ligne blanche doit être frappée, puis appuie sur `Entrée`. Ensuite, `F10` activera l'auto-frappe.
- Les choix d'histoire (FIGHT / ACT / ITEM / MERCY) restent **manuels** : le bot ne confirme jamais à ta place, pour ne pas casser une route pacifiste.

## Réglages (`config.json`)

- `window_title` : titre de la fenêtre du jeu (par défaut `UNDERTALE YELLOW`).
- `vision.bullet_white_min` : seuil de blanc pour les projectiles — baisse-le si certains projectiles ne sont pas détectés.
- `vision.soul_hsv_ranges` : couleurs de l'âme reconnues (rouge et jaune par défaut). Ajoute une plage si ton âme est d'une autre couleur (bleu, vert...).
- `dodge.soul_speed_px_s` : vitesse de déplacement de l'âme en pixels/seconde — augmente-la si le bot bouge trop lentement.
- `dodge.step_ms` / `dodge.cooldown_ms` : durée et fréquence des pressions de touches.
- `keys` : raccourcis personalisables.

## Dépannage

- **« Fenêtre introuvable »** : vérifie que le jeu est lancé et que `window_title` correspond au titre de la fenêtre.
- **Le bot esquive n'importe comment** : appuie sur `F9` pour l'aide visuelle ; si la boîte verte est mal placée, ajuste `vision.box_white_min`.
- **L'âme n'est pas détectée** : mets `F9`, et si le cercle cyan n'apparaît pas, élargis `soul_hsv_ranges`.
- **Le jeu ignore les touches** : lance le bot en administrateur.

## Avertissement

Outil à usage personnel et local, pour un jeu solo. Utilise-le de manière responsable : Les sauvegardes du jeu peuvent enregistrer un état mi-automatisé, garde toujours `F12` sous la main.
