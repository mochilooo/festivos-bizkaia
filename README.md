# Festivos Bizkaia

Calendario iCalendar suscribible desde Apple Calendar con los festivos generales de Euskadi, el festivo territorial de Bizkaia y los festivos locales de Bilbao y Barakaldo.

## Fuente oficial

La fuente principal es el calendario laboral publicado por Open Data Euskadi. El conjunto oficial incluye los festivos de la Comunidad Autónoma, de los Territorios Históricos y de los municipios vascos. La licencia indicada en el catálogo es CC BY 4.0.

- [Catálogo 2027](https://opendata.euskadi.eus/catalogo/-/calendario-laboral-de-euskadi-para-el-2027/)
- [API REST oficial](https://opendata.euskadi.eus/api-work-calendar/?api=work-calendar)
- [Documentación de la API](https://opendata.euskadi.eus/api-work-calendar/)
- [Calendario iCalendar 2027](https://opendata.euskadi.eus/contenidos/ds_eventos/calendario_laboral_2027/opendata/calendario_laboral_2027.ics)

## Reglas de selección y deduplicación

- Se incluyen los eventos generales de Euskadi, los de Bizkaia y los de Bilbao y Barakaldo.
- Los festivos locales de otros municipios quedan excluidos.
- Se considera duplicado un evento con la misma fecha y el mismo nombre normalizado.
- Si ese mismo festivo aplica a más de un ámbito incluido, se publica una sola entrada y se fusionan los ámbitos en su descripción.
- Dos festivos distintos en la misma fecha se conservan como eventos separados.
- Cada evento es de día completo y tiene un UID estable para que Apple Calendar pueda sincronizar las actualizaciones.

La localidad y el ámbito se leen de los campos de descripción del feed oficial, no de LOCATION (que la fuente no rellena).

## Resultado validado para 2027

El feed oficial contiene 297 eventos. El generador selecciona y deduplica 14 entradas:

- 11 festivos generales de Euskadi.
- 1 festivo territorial de Bizkaia: San Ignacio de Loyola, 31 de julio.
- 1 festivo local de Barakaldo: Nuestra Señora del Carmen, 16 de julio.
- 1 festivo local de Bilbao: Viernes de la Semana Grande, 27 de agosto.

Las pruebas automáticas verifican la deduplicación, el filtrado por ámbito, los días completos y el plegado de líneas UTF-8 de iCalendar.

## Estado del proyecto

- [x] Repositorio y fuente oficial.
- [x] Inspección del formato real del feed.
- [x] Generador del calendario.
- [x] Filtrado de ámbitos y deduplicación.
- [x] Pruebas automáticas.
- [x] Generación y validación del calendario 2027 mediante GitHub Actions.
- [x] Workflow de despliegue a GitHub Pages preparado.\n- [ ] Activar GitHub Pages una vez en Settings → Pages → Build and deployment → Source: GitHub Actions.

## Ejecución local

```bash
python -m unittest discover -s tests -v
python scripts/inspect_source.py 2027
python scripts/build_calendar.py 2027
```

El workflow de GitHub Actions ejecuta las pruebas, inspecciona el feed oficial, genera el calendario y conserva los archivos como artefacto de la ejecución.

## Publicación prevista

La URL objetivo para Apple Calendar será:

`https://mochilooo.github.io/festivos-bizkaia/festivos-bizkaia.ics`

Todavía no está activa porque GitHub Pages aún no está habilitado en la configuración del repositorio. Para activarlo una sola vez: abre Settings → Pages → Build and deployment → Source, selecciona GitHub Actions y guarda. El workflow de despliegue ya está preparado; después verificaremos que la URL pública sirve el archivo iCalendar.

## Atribución

Datos de Open Data Euskadi, Gobierno Vasco. Licencia CC BY 4.0 según la ficha del conjunto de datos.
