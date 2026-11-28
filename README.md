# Watchlist de Aleof23

- La web se regenera cada día (06:00 UTC), al subir cambios, o a mano en Actions > Publicar web > Run workflow.
- `sync.py` intenta leer tu watchlist de Letterboxd. Si no puede, usa `watchlist.csv`.
- `enrich.py` añade pósters, notas y plataformas (necesita el secreto TMDB_API_KEY).
- Para actualizar a mano: exporta tus datos de Letterboxd y reemplaza `watchlist.csv`.
