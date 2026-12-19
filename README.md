# LegoMaps

Sous Windows avec Python 3.10 ou plus récent, double-cliquez sur Lancer.bat. Pour une installation manuelle, exécutez ces commandes dans le dossier du projet.

    python -m pip install -r requirements.txt
    python app.py

Chaque lancement réserve un port libre. Si le navigateur ne démarre pas, ouvrez l’adresse locale affichée dans la console. Fermez le serveur avec Ctrl+C.

1. Dans Google Maps, faites un clic droit sur le centre voulu et copiez les coordonnées. Une URL longue avec @ fonctionne aussi et utilise le centre de la vue. Les liens raccourcis ne sont pas pris en charge.
2. Choisissez un carré de 40 à 1 200 mètres. Essayez 40 m sur 64 tenons pour une maison ou 120 m sur 128 tenons pour une rue.
3. Générez la maquette. Parcourez les couches, exportez les quantités en CSV ou imprimez toutes les étapes en PDF.

Pour choisir directement sur une carte intégrée, définissez la variable d’environnement GOOGLE_MAPS_API_KEY avant le lancement avec une clé Maps JavaScript API autorisée pour l’origine locale 127.0.0.1 sur les ports utilisés. La clé est visible dans le navigateur. Sans clé, le copier-coller fonctionne.

Les données proviennent des contributeurs OpenStreetMap (https://www.openstreetmap.org/copyright). Le programme utilise l’API OpenStreetMap pour les petites zones puis Overpass en secours ou pour les grandes zones. L’exemple hors ligne paris.json représente le quartier de l’Hôtel de Ville sur 400 m. Données dérivées © contributeurs OpenStreetMap, sous licence ODbL (https://www.openstreetmap.org/copyright).

Choisissez 32, 64, 96 ou 128 tenons de côté, soit 1, 4, 9 ou 16 plaques de 32 × 32. Les commandes de rotation et de vue du dessus modifient seulement l’aperçu. La notice reste orientée au nord. Les routes ont une largeur minimale et les hauteurs sont symboliques. Le sol est plat. Les petits détails, les cours intérieures et les objets complexes en plusieurs parties peuvent manquer. Le nombre de briques est calculé pour la notice proposée sans garantie de minimum. Vérifiez la disponibilité des couleurs avant achat.

Tests hors ligne avec python -m unittest. Le contrôle facultatif python check_ui.py demande Playwright et Edge.



### Détails des bâtiments

La maison avec garage est un exemple fictif hors ligne. Les projets réels utilisent les contours, parties de bâtiments, hauteurs et indications de toiture disponibles dans OpenStreetMap. Les pentes sont construites en gradins. Les volumes sont pleins, avec au maximum 22 couches au-dessus du sol. Les hauteurs manquantes sont estimées. Les portes et fenêtres sont décoratives et leur emplacement est calculé. Pour les voir, choisissez au maximum 1,65 m par tenon et des murs assez hauts. Les petits cadrages interrogent au minimum 100 m de côté pour récupérer les bâtiments en bordure, puis découpent la zone sélectionnée.

### Sources en France

En mode Auto, dans le rectangle géographique de la métropole et de la Corse, la BD TOPO IGN remplace les contours OSM quand des bâtiments sont disponibles. La photo aérienne IGN sert à estimer les espaces verts et certaines couleurs de toiture. Les données manquantes sont approximées. Les pentes sont calculées et les ouvertures sont fictives. Les fragments de bâtiments coupés à moins de 22 % de leur surface sont écartés. Le mode OpenStreetMap seul désactive les appels IGN. Les services reçoivent les limites géographiques demandées.

Exemple versailles.json et quartier.png, données dérivées © IGN BD TOPO et ORTHO (https://cartes.gouv.fr), © contributeurs OpenStreetMap (ODbL). Centre 48.80196, 2.17700, 40 m sur 96 tenons.

### Toitures LiDAR HD

En mode Auto ou IGN en métropole, le modèle numérique de hauteur [MNH LiDAR HD de l’IGN](https://www.data.gouv.fr/datasets/mnh-lidar-hd) est demandé en GeoTIFF sur la grille de la maquette. La résolution native est de 50 cm. Le programme filtre les points aberrants par bâtiment et convertit les hauteurs en 2 à 32 couches de briques. La mention sous l’aperçu indique combien de bâtiments disposent de mesures suffisantes. Les autres gardent leur profil estimé. Le terrain reste plat et les ouvertures sont fictives. Des arbres ou des décalages de contours peuvent modifier les hauteurs.

Pour comparer, choisissez « LiDAR HD » ou « Estimation sans LiDAR » puis cliquez sur « Versailles · IGN hors ligne ». Les deux exemples utilisent le même cadrage de 40 m sur 96 tenons. Le fichier versailles_lidar.json et la capture lidar.png utilisent aussi le MNH LiDAR HD © IGN.

### Orientation des murs

Par défaut, le programme choisit la plus longue façade du bâtiment au centre ou à proximité et tourne toute la grille pour aligner ce mur sur les tenons. Les petits écarts de tracé proches des axes sont corrigés avant le calcul des briques. La largeur reste identique mais les coins du carré changent. La zone téléchargée est donc élargie pour couvrir les coins. Les maisons orientées différemment peuvent conserver des marches. Pour conserver le cadrage initial, choisissez « Garder le nord en haut ». La flèche de la notice indique le nord.

Les exemples aligned.json, aligned_lidar.json et aligned.png utilisent les mêmes sources IGN et OpenStreetMap que les exemples de Versailles, avec la grille alignée sur la maison centrale.

### Déplacer la zone

Faites glisser la maquette avec la souris ou le doigt. Les flèches du clavier et celles au-dessus de la maquette déplacent le centre de 10 % du côté dans la direction affichée à l’écran. La vue du dessus et les rotations sont conservées. Les flèches restent disponibles pour modifier les champs du formulaire.

Après 420 ms sans mouvement, la zone, la notice et la liste des briques sont recalculées en ligne. Cela fonctionne aussi depuis les exemples géographiques hors ligne de Versailles et Paris. La maison fictive ne possède pas de coordonnées. Si Google Maps est intégré, un clic ou un déplacement sur la carte recalcule également la zone.
<<<<<<< HEAD

### Mode balade

Ouvrez « Mode balade » pour marcher dans le quartier de la maquette affichée. La vue nécessite WebGL 2. Le départ est placé sur un espace libre, de préférence une rue. La mini-carte garde le nord en haut.

- ZQSD ou WASD pour marcher, Maj pour courir.
- Flèches haut et bas pour avancer ou reculer, gauche et droite pour tourner.
- Faites glisser la souris pour regarder autour de vous.
- « Maquette ici » génère une notice au point atteint. Échap ou « Quitter » conserve la maquette initiale.

La balade utilise une grille orientée au nord de 1 m par tenon. Le détail peut donc différer de la maquette alignée. Le programme charge une zone de 192 m de côté et demande les voisines à moins de 84 m du bord. Il conserve jusqu’à 12 zones dans le navigateur pendant la balade et 24 dans le serveur Python pendant son exécution. Les coordonnées des zones sont envoyées aux services cartographiques selon la source choisie. Si une zone manque, sa limite reste bloquée et un nouvel essai a lieu après 30 secondes. Si la première requête échoue ou pour la maison fictive, la balade reste limitée à la plaque locale.

Le test « python check_walk.py » simule un aller-retour entre deux zones sans réseau avec Edge et Playwright.
=======
>>>>>>> origin/main
