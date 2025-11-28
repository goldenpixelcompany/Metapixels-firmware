# Metapixels Firmware

Firmware MicroPython pour le contrôle de pixels LED RGB via réseau WiFi sur ESP32.

## Description

Ce firmware permet de contrôler des pixels LED RGB connectés à un ESP32 via WiFi. Le système fonctionne en deux modes :
- **Mode Affichage** : Réception de données UDP pour l'affichage des couleurs
- **Mode Configuration** : Configuration via TCP pour paramétrer les pixels

## Caractéristiques

- Contrôle de 3 pixels RGB via PWM
- Communication UDP pour la réception des données d'affichage
- Mode configuration TCP pour paramétrer les pixels
- Fichier de configuration persistant (`pix.conf`)
- Application de correction gamma et réglage de luminosité
- LED de feedback intégrée

## Configuration matérielle

### Pins utilisés

- **LED de feedback** : Pin 2
- **Pixel A** : 
  - Rouge : Pin 27
  - Vert : Pin 14
  - Bleu : Pin 12
- **Pixel B** :
  - Rouge : Pin 4
  - Vert : Pin 16
  - Bleu : Pin 17
- **Pixel C** :
  - Rouge : Pin 5
  - Vert : Pin 18
  - Bleu : Pin 19

## Installation

1. Flasher MicroPython sur votre ESP32
2. Transférer les fichiers suivants sur l'ESP32 :
   - `boot.py`
   - `main.py`
   - `pix.conf`

## Configuration réseau

Modifier les variables suivantes dans `main.py` :

```python
ssid = 'Votre_SSID_WiFi'
WPA = 'Votre_Mot_De_Passe'
```

## Fichier de configuration (`pix.conf`)

Le fichier `pix.conf` permet de configurer les paramètres suivants :

- `coord` : Coordonnées des pixels (ex: `coord=0,0,4`)
- `frametime` : Temps entre chaque frame (ex: `frametime=1/60` pour 60 FPS)
- `gamma` : Valeur de correction gamma (ex: `gamma=2.0`)
- `luminosite` : Plage de luminosité min,max (ex: `luminosite=0,254`)

## Utilisation

### Mode Affichage

Le firmware écoute sur le port UDP **37020** pour recevoir les données d'affichage. Les données doivent être envoyées au format RGB pour chaque pixel de l'installation.

### Mode Configuration

Pour activer le mode configuration, envoyer le message spécial `\xff\xff\xff` via UDP.

Le serveur TCP écoute sur le port **441** et accepte les commandes suivantes :

- `b <pixel>` : Fait clignoter un pixel (0, 1, ou 2)
- `l <min> <max>` : Définit la plage de luminosité (ex: `l 3 248`)
- `f <frametime>` : Définit le temps entre les frames (ex: `f 1/24`)
- `g <gamma>` : Définit la valeur gamma (ex: `g 2.2`)
- `c <pixel> <coordonnee>` : Définit la coordonnée d'un pixel (ex: `c 0 1 41`)
- `i` : Liste la configuration actuelle
- `e` : Sauvegarde et quitte le mode configuration

## Structure du projet

- `boot.py` : Script exécuté au démarrage de l'ESP32
- `main.py` : Code principal du firmware
- `pix.conf` : Fichier de configuration persistant

## Développement

### Constantes importantes

- `NUMPIX` : Nombre total de pixels de l'installation (125 par défaut)
- `MINWAITTIME` : Temps d'attente minimum entre chaque itération (1/144 seconde)
- `CONFWAIT` : Temps d'attente avant timeout en mode configuration (10 secondes)
- `PORT` : Port TCP pour le mode configuration (441)

### Monitoring mémoire

Pour activer le monitoring de la mémoire, modifier :
```python
MEMORYMONITOR = True
MONITORPRINTTIME = 5  # Temps entre les affichages (en secondes)
```

## Auteur

Golden Pixel Company

