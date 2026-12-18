# Plugin Ski pour PhoneBox

[English](README.md)

Affiche sur le panneau PhoneBox, pour une station de ski : son état (ouverte, partielle, fermée), la neige **déclarée
par la station** au pied et au sommet, les pistes et remontées ouvertes, la date de la dernière chute, le vent, et la
météo du samedi et du dimanche. Une carte par station : on place deux widgets pour deux stations.

Deux pièces :

- `collector/` : un script Python (bibliothèque standard seulement) qui lit les sources et pousse une valeur
  `ski.<station>` à l'agent PhoneBox. Un plugin PhoneBox ne peut pas faire de requête réseau lui-même.
- `plugin/ski/` : le plugin PhoneBox (API 1) qui affiche ces valeurs. Il ne lit que les valeurs `ski.*`.

## Installation

1. **Collecteur** (une fois, depuis `collector/`) : `python3 ski_collector.py` pour essayer, puis `./install.sh` pour
   le lancer toutes les heures (tâche `launchd` de votre compte ; journal : `~/Library/Logs/phonebox-ski.log` ;
   `./install.sh --remove` pour l'enlever).
2. **Plugin** : copier `plugin/ski/` dans `~/Library/Application Support/PhoneBox/plugins/ski/`, ou l'installer depuis
   *Réglages PhoneBox › General › Plugins*. Cliquer **Rescan**, lire ce que le plugin lit (« valeurs `ski.` »), puis
   l'activer.
3. Ajouter le widget **Station de ski** sur une page, une fois par station, et régler sa **clé** (`sept-laux`,
   `alpe-d-huez`, …). Taille par défaut : 6 colonnes sur 12, donc deux widgets tiennent côte à côte.

## Ajouter une station

Ajouter une entrée dans `collector/stations.json` : `slug` (clé poussée, `ski.<slug>`), `name`, `skiradar`
(identifiant SkiRadar), `massif`, `lat`, `lon`, `baseM`, `summitM` (altitudes du pied et du sommet, en mètres). Les
identifiants se listent avec
`curl "https://api.skiradar.fr/api/v1/geo-feed?niche=montagne&massif=alpes-du-nord&limit=500"` (champs `id`, `massif`,
`geo`, `altitudes`). Une station sans bloc `neige` dans ce flux (environ la moitié) s'affichera « Inconnue » avec le badge
« à vérifier » : le flux n'a rien de déclaré pour elle.

## « À vérifier » et état de la station

Les chiffres sont ceux que l'office de tourisme déclare, relayés par SkiRadar avec l'heure du relevé. La carte montre un
badge « à vérifier » quand ce relevé a plus de 48 h, ou qu'il manque alors que la station n'est pas fermée. Il n'y a pas
de comparaison avec un modèle : un modèle de neige ne connaît pas la neige travaillée ni le vent, et il aurait marqué à
tort de bonnes mesures. La valeur modélisée (Open-Meteo) reste affichée en petit, étiquetée « modèle », et n'est jamais
mélangée à la mesure ; si la mesure manque en saison, elle s'affiche seule. Station fermée : « Fermée », sans zéros
trompeurs. Le vent affiché est celui du modèle, au sommet. Le risque d'avalanche n'est plus affiché : le bulletin
officiel de Météo-France demande une clé d'accès.

## Sources et attributions

- Neige, pistes, remontées, état et dernière chute : [skiradar.fr](https://skiradar.fr) (flux public
  [geo-feed](https://www.data.gouv.fr/dataservices/skiradar-feed-json-des-stations-de-ski-francaises)), qui relaie les
  chiffres déclarés par les stations (ANMSM et sites officiels). Un appel par massif et par heure. Le code de lecture
  est isolé dans `collector/sources.py`.
- Météo du week-end, neige modélisée et vent : [Open-Meteo](https://open-meteo.com) (CC BY 4.0).

## Tests

```
cd collector && python3 -m unittest discover -s tests -t .
cd plugin && node --test tests/*.test.js
```
