# Festivos Bizkaia

Calendario iCalendar suscribible para Apple Calendar con los festivos oficiales de:

- España (festivos nacionales).
- Euskadi (festivos autonómicos).
- Bizkaia (festivos del territorio histórico).
- Bilbao (festivos locales).
- Barakaldo (festivos locales).

## Objetivo

Publicar un único archivo `.ics` en una URL estable mediante GitHub Pages. El calendario se actualizará automáticamente cuando las fuentes oficiales publiquen los calendarios de nuevos años.

## Fuente principal

Open Data Euskadi — Calendario laboral de Euskadi:

- Catálogo: https://opendata.euskadi.eus/catalogo/-/calendario-laboral-de-euskadi-para-el-2027/
- API REST oficial: https://opendata.euskadi.eus/api-work-calendar/?api=work-calendar
- Documentación de la API: https://opendata.euskadi.eus/api-work-calendar/

El conjunto de datos oficial incluye festivos de la Comunidad Autónoma, territorios históricos y municipios vascos, y se publica con frecuencia anual. La implementación debe consumir los datos oficiales y conservar la procedencia y el ámbito territorial de cada evento.

## Criterios de calidad

- No inventar ni calcular festivos locales a partir de calendarios de años anteriores.
- No publicar un año como completo si faltan sus fiestas locales oficiales.
- Distinguir claramente el ámbito de cada festivo en el título o descripción.
- Evitar duplicados cuando una fecha sea festiva en varios ámbitos.
- Mantener identificadores UID estables para que Apple Calendar actualice eventos existentes.
- Usar zona horaria Europe/Madrid y eventos de día completo.
- Registrar la fecha de última actualización y el estado de cobertura de cada año.

## Publicación prevista

GitHub Pages servirá el calendario desde una ruta estable, por ejemplo:

`https://mochilooo.github.io/festivos-bizkaia/festivos-bizkaia.ics`

Esta URL será válida cuando Pages esté habilitado y el workflow haya publicado correctamente el archivo.

## Estado

Repositorio inicializado. Pendiente implementar y probar el importador de la fuente oficial, el generador iCalendar, las pruebas automáticas y el despliegue en GitHub Pages.

## Fuentes y licencia

Los datos de festivos se obtienen de Open Data Euskadi, Gobierno Vasco. Consultar la ficha de cada conjunto de datos para sus condiciones de reutilización y atribución.
