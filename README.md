# Festivos Bizkaia

Proyecto para generar un calendario iCalendar suscribible desde Apple Calendar con los festivos oficiales de España y Euskadi, incluyendo Bizkaia y los municipios de Bilbao y Barakaldo.

## Fuente de datos

La fuente principal es el calendario laboral publicado por Open Data Euskadi. El conjunto oficial incluye festivos de la Comunidad Autónoma, de los Territorios Históricos y de todos los municipios vascos; publica distribuciones JSON, CSV e iCalendar. La licencia indicada en el catálogo es CC BY 4.0.

- [Catálogo 2027](https://opendata.euskadi.eus/catalogo/-/calendario-laboral-de-euskadi-para-el-2027/)
- [API REST oficial](https://opendata.euskadi.eus/api-work-calendar/?api=work-calendar)
- [Documentación de la API](https://opendata.euskadi.eus/api-work-calendar/)
- [Calendario iCalendar 2027](https://opendata.euskadi.eus/contenidos/ds_eventos/calendario_laboral_2027/opendata/calendario_laboral_2027.ics)

## Criterio técnico

No vamos a deducir las fiestas locales por tradición ni copiar fechas de años anteriores. El calendario publicado debe conservar el ámbito de aplicación de cada evento. Antes de generar el archivo definitivo, se inspecciona el formato real del feed para identificar cómo representa municipio, territorio y ámbito general.

## Estado

- [x] Repositorio creado.
- [x] Fuente oficial identificada.
- [x] Script inicial para inspeccionar el feed iCalendar.
- [x] Workflow de GitHub Actions para inspección manual y mensual.
- [ ] Verificar los campos reales de localidad y ámbito.
- [ ] Implementar el filtrado de España, Euskadi, Bizkaia, Bilbao y Barakaldo.
- [ ] Generar y validar el archivo `.ics`.
- [ ] Añadir pruebas automáticas.
- [ ] Publicar con GitHub Pages y configurar actualización automática.

## Inspección

Ejecutar localmente:

```bash
python scripts/inspect_source.py 2027
```

O desde GitHub: **Actions → Inspect official calendar source → Run workflow**. El workflow mensual comprueba el calendario del año siguiente.

El informe muestra los campos iCalendar, las ubicaciones detectadas y ejemplos de eventos. Esta inspección es un paso deliberado: evita publicar eventos municipales con un ámbito equivocado.

## Publicación prevista

Cuando el generador y el filtrado estén verificados, GitHub Pages publicará el calendario en:

`https://mochilooo.github.io/festivos-bizkaia/festivos-bizkaia.ics`

La URL no estará activa hasta completar el generador y habilitar Pages.

## Atribución

Datos de Open Data Euskadi, Gobierno Vasco. Licencia CC BY 4.0 según la ficha del conjunto de datos.
