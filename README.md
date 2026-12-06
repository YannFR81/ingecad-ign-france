# ingecad-ign-france

French IGN projections (Lambert 93, CC42 to CC50) and IGN Geoplateforme imagery (HR orthophoto, infrared, Plan IGN map, transparent cadastre) for IngeCAD.

---

### English

**IGN France** adds French coordinate reference systems and IGN Geoplateforme WMS imagery to IngeCAD (0.8.0 and later).

#### Commands

* **`GEOREFIGN`** (alias **`GIGN`**) — Declares the drawing's projection using IngeCAD's standard georeferencing (`core.georef`), so `LATLON`, `SATIMAGE`, DEM commands and KML import/export from the Terrain plugin work out of the box.
  * Supported projections: **RGF93 / Lambert 93** (`EPSG:2154`) and **RGF93 / CC42 to CC50** (`EPSG:3942` to `EPSG:3950`).
  * Automatically guesses the projection from the drawing's coordinates when possible, or lets you find the CC zone from a site latitude.
  * Prompt: `Projection [Lambert93/CC42/CC43/CC44/CC45/CC46/CC47/CC48/CC49/CC50/Latitude/Remove] <Lambert93>:` (you can also type an EPSG code directly, e.g. `2154` or `3944`).

* **`ORTHOIGN`** (alias **`OIGN`**) — Fetches imagery from the IGN Geoplateforme WMS (`https://data.geopf.fr/wms-r/wms`) directly in the drawing's projection (no resampling), saves it beside the drawing, and inserts it as an `IMAGE` on layer `IGN-<LAYER>` with a source credit `TEXT` entity.
  * **Three ways to choose the area:**
    1. Select a closed boundary (`Select the boundary (Enter for two corners or the view):`).
    2. Press Enter and pick two corners (`Specify first corner or [View]:`).
    3. Choose **`View`** (`V`) in model space to cover the current viewport.
  * **Prompts:**
    * `Resolution in metres per pixel or [Layer] <0.2>:`
    * `Layer [Ortho/Infrared/Map/Cadastre] <HR orthophoto (BD ORTHO 20 cm)>:`
    * `Clip the image to the boundary? [Yes/No] <Yes>:`
  * **Available layers:**
    * **Ortho** (`IGN-ORTHO`) — HR orthophoto (BD ORTHO, 0.2 m/px default, JPEG).
    * **Infrared** (`IGN-IRC`) — Colour infrared orthophoto (IRC, 0.2 m/px default, JPEG).
    * **Map** (`IGN-PLAN`) — Plan IGN map (0.5 m/px default).
  * Images are saved as JPEG, or as PNG when they have transparency (the cadastre, or any image clipped to a non-rectangular boundary).
    * **Cadastre** (`IGN-CADASTRE`) — Parcellaire Express cadastre (0.1 m/px default, transparent PNG; kept above opaque orthophotos).
  * Areas larger than 4096 px per side are automatically fetched in blocks and stitched together.

**Menu:** `IGN France` ▸ `Georeference in Lambert 93 / CC...` and `IGN orthophoto, map or cadastre...`

#### Installation

* From IngeCAD's extension manager (*Extensions* tab), or
* Manually by copying the `ign_france/` folder into `~/.config/IngeCAD/plugins/` (Windows: `%APPDATA%\IngeCAD\plugins\`) and enabling it in the interface.

#### Data source and limitations

* **Data source:** IGN Geoplateforme (`data.geopf.fr`), **Licence Ouverte Etalab 2.0**. The source credit is placed on the drawing as required by the licence.
* **Limitations:** Images are static snapshots saved beside the drawing (not a live streaming layer). Requires the bundled **Terrain** plugin shipped with IngeCAD 0.8.0 or later.
* **Plugin licence:** GPL-3.0-or-later.

---

### Español

**IGN France** añade a IngeCAD (0.8.0 y posteriores) las proyecciones francesas del IGN y las imágenes WMS de la Geoplataforma del IGN.

#### Comandos

* **`GEOREFIGN`** (alias **`GIGN`**) — Declara la proyección del dibujo mediante la georreferenciación estándar de IngeCAD (`core.georef`), de modo que `LATLON`, `SATIMAGE`, los MNT y la importación/exportación KML del complemento Terreno funcionan directamente.
  * Proyecciones admitidas: **RGF93 / Lambert 93** (`EPSG:2154`) y **RGF93 / CC42 a CC50** (`EPSG:3942` a `EPSG:3950`).
  * Propone la proyección a partir de las coordenadas del dibujo cuando es posible, o calcula la zona CC a partir de la latitud de la obra.
  * Solicitud: `Proyección [Lambert93/CC42/.../CC50/Latitud(L)/Quitar(R)] <Lambert93>:` (también acepta códigos EPSG directos como `2154` o `3944`).

* **`ORTHOIGN`** (alias **`OIGN`**) — Descarga imágenes del servicio WMS de la Geoplataforma del IGN (`https://data.geopf.fr/wms-r/wms`) directamente en la proyección del dibujo (sin remuestreo), las guarda junto al dibujo y las inserta como `IMAGE` en la capa `IGN-<CAPA>` con su texto de atribución.
  * **Tres formas de elegir la zona:**
    1. Designar un contorno cerrado (`Designe el contorno (Intro para dos esquinas o la vista):`).
    2. Pulsar Intro y marcar dos esquinas (`Precise primera esquina o [Vista(V)]:`).
    3. Elegir **`Vista(V)`** en el espacio modelo para usar la vista actual en pantalla.
  * **Solicitudes:**
    * `Resolución en metros por píxel o [Capa(L)] <0.2>:`
    * `Capa [Orto(O)/Infrarroja(I)/Mapa(M)/Catastro(C)] <Ortofoto HR (BD ORTHO 20 cm)>:`
    * `¿Recortar la imagen al contorno? [Sí(Y)/No(N)] <Sí>:`
  * **Capas disponibles:**
    * **Orto** (`IGN-ORTHO`) — Ortofoto HR (BD ORTHO, 0,2 m/px por defecto, JPEG).
    * **Infrarroja** (`IGN-IRC`) — Ortofoto infrarroja color (IRC, 0,2 m/px por defecto, JPEG).
    * **Mapa** (`IGN-PLAN`) — Mapa Plan IGN (0,5 m/px por defecto).
  * Las imágenes se guardan en JPEG, o en PNG cuando tienen transparencia (el catastro, o una imagen recortada a un contorno no rectangular).
    * **Catastro** (`IGN-CADASTRE`) — Catastro Parcellaire Express (0,1 m/px por defecto, PNG transparente; permanece visible encima de las ortofotos).
  * Las zonas mayores de 4096 px por lado se descargan por bloques y se unen automáticamente.

**Menú:** `IGN Francia` ▸ `Georreferenciar en Lambert 93 / CC...` y `Ortofoto, mapa o catastro del IGN...`

#### Instalación

* Desde el gestor de extensiones de IngeCAD (pestaña *Extensiones*), o
* Manualmente copiando la carpeta `ign_france/` en `~/.config/IngeCAD/plugins/` (Windows: `%APPDATA%\IngeCAD\plugins\`) y activándola desde la interfaz.

#### Fuente de datos y limitaciones

* **Fuente:** Geoplataforma del IGN (`data.geopf.fr`), **Licence Ouverte Etalab 2.0**. La mención exigida por la licencia se conserva en el dibujo.
* **Limitaciones:** Las imágenes son archivos estáticos guardados junto al dibujo (no un flujo continuo). Requiere el complemento **Terreno** incluido con IngeCAD 0.8.0 o posterior.
* **Licencia de la extensión:** GPL-3.0-or-later.

---

### Français

**IGN France** ajoute à IngeCAD (0.8.0 et suivants) les projections françaises de l'IGN et l'imagerie WMS de la Géoplateforme IGN.

#### Commandes

* **`GEOREFIGN`** (alias **`GIGN`**) — Déclare la projection du dessin via le géoréférencement standard d'IngeCAD (`core.georef`), afin que `LATLON`, `SATIMAGE`, les MNT et l'import/export KML du module Terrain fonctionnent directement.
  * Projections gérées : **RGF93 / Lambert 93** (`EPSG:2154`) et **RGF93 / CC42 à CC50** (`EPSG:3942` à `EPSG:3950`).
  * Devine la projection d'après les coordonnées du dessin lorsque c'est possible, ou trouve la zone CC à partir de la latitude du chantier.
  * Invite : `Projection [Lambert93/CC42/.../CC50/Latitude/Retirer(R)] <Lambert93> :` (accepte aussi directement les codes EPSG `2154` ou `3942` à `3950`).

* **`ORTHOIGN`** (alias **`OIGN`**) — Télécharge l'image depuis le WMS de la Géoplateforme IGN (`https://data.geopf.fr/wms-r/wms`) directement dans la projection du dessin (sans rééchantillonnage), l'enregistre à côté du dessin et l'insère comme `IMAGE` sur le calque `IGN-<COUCHE>` avec sa mention de source.
  * **Trois façons de choisir la zone :**
    1. Sélectionner un contour fermé (`Sélectionnez le contour (Entrée pour deux coins ou la vue) :`).
    2. Appuyer sur Entrée puis indiquer deux coins (`Spécifiez le premier coin ou [Vue(V)] :`).
    3. Choisir **`Vue(V)`** en espace objet pour couvrir la vue affichée à l'écran.
  * **Invites :**
    * `Résolution en mètres par pixel ou [Couche(L)] <0.2> :`
    * `Couche [Ortho/Infrarouge(I)/Plan(M)/Cadastre] <Orthophoto HR (BD ORTHO 20 cm)> :`
    * `Découper l'image au contour ? [Oui(Y)/Non(N)] <Oui> :`
  * **Couches disponibles :**
    * **Ortho** (`IGN-ORTHO`) — Orthophoto HR (BD ORTHO, 0,2 m/px par défaut, JPEG).
    * **Infrarouge** (`IGN-IRC`) — Orthophoto infrarouge couleur (IRC, 0,2 m/px par défaut, JPEG).
    * **Plan** (`IGN-PLAN`) — Plan IGN (0,5 m/px par défaut).
  * Les images sont enregistrées en JPEG, ou en PNG quand elles ont de la transparence (le cadastre, ou une image découpée à un contour non rectangulaire).
    * **Cadastre** (`IGN-CADASTRE`) — Cadastre Parcellaire Express (0,1 m/px par défaut, PNG transparent ; reste visible au-dessus des orthophotos).
  * Au-delà de 4096 px de côté, la zone est découpée en blocs puis réassemblée automatiquement.

**Menu :** `IGN France` ▸ `Géoréférencer en Lambert 93 / CC...` et `Orthophoto, Plan IGN ou cadastre...`

#### Installation

* Depuis le gestionnaire d'extensions d'IngeCAD (onglet *Extensions*), ou
* Manuellement en copiant le dossier `ign_france/` dans `~/.config/IngeCAD/plugins/` (Windows : `%APPDATA%\IngeCAD\plugins\`) puis en l'activant dans l'interface.

#### Source des données et limites

* **Source :** Géoplateforme IGN (`data.geopf.fr`), **Licence Ouverte Etalab 2.0**. La mention de source exigée par la licence est conservée sur le dessin.
* **Limites :** L'image insérée est figée à côté du dessin (ce n'est pas un flux en direct). Nécessite le module **Terrain** livré avec IngeCAD 0.8.0 ou ultérieur.
* **Licence de l'extension :** GPL-3.0-or-later.
