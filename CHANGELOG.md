# Changelog

## 0.2.0
- Rewrote source code, comments, and source strings in English.
- Added French (`fr`) and Spanish (`es`) UI translations under `ign_france/i18n/`.
- Added the `View` (`Vue(V)` / `Vista(V)`) option in `ORTHOIGN` to fetch imagery for the current model-space viewport.
- Added an explicit error message when an unknown layer is entered at the layer prompt.

## 0.1.0
- Initial release with French interface (`GEOREFIGN` / `GIGN` and `ORTHOIGN` / `OIGN`).
- Support for Lambert 93 (`EPSG:2154`) and CC42–CC50 (`EPSG:3942`–`3950`), with coordinate-based guessing and latitude-based CC zone selection.
- Support for IGN Geoplateforme WMS layers: HR orthophoto (0.2 m), IRC (0.2 m), Plan IGN (0.5 m), and transparent Cadastre (0.1 m), with automatic 4096 px tiling and Etalab 2.0 attribution.
