# Memex · Guía de uso (Español, v0.9.57)

[简体中文](UserGuide.zh-CN.md) | [English](UserGuide.en.md) | **Español** | [Português](UserGuide.pt.md) · [हिन्दी](UserGuide.hi.md)

Buscador **local-first** para Windows: busca **nombres de archivo** y **texto dentro de documentos** a la vez. Sin cuenta. La indexación, el análisis y el OCR se ejecutan en tu equipo; las únicas conexiones son la comprobación de actualizaciones, los informes de error despersonalizados y la traducción que tú actives.

## Instalación

Ejecuta `Memex-Setup-vX.Y.Z.exe` (unos 93 MB). Instalado ocupa unos 255 MB.

- Elige la carpeta de instalación (por defecto `%LOCALAPPDATA%\Memex\App`).
- Elige el **idioma de la app** (简体中文 / English / Español / Português / हिन्दी).
- No requiere permisos de administrador. Se crea un acceso directo en el escritorio.

No tiene firma de código, así que SmartScreen puede mostrar «Windows protegió tu PC». Pulsa **Más información → Ejecutar de todas formas**. Es lo esperado, no malware.

## Primer arranque

Empieza a indexar Escritorio / Documentos / Descargas y continúa en segundo plano. **La búsqueda por nombre está disponible en segundos**; el texto se añade a medida que se lee. Cerrar la ventana solo la oculta en la bandeja; para salir, usa el menú de la bandeja.

Para elegir tus carpetas: **Ajustes → Alcance del índice → Añadir carpeta**, luego **Actualizar alcance actual**.

## Buscar

Escribe un nombre de archivo, de carpeta o una palabra dentro de un documento. Los resultados aparecen mientras escribes (unos 0,18 s después de parar).

| Escribes | Obtienes |
|---|---|
| `微信` | archivos/carpetas con ese nombre y documentos que lo contienen |
| `ext:pdf 合同` | solo PDF |
| `size:>10m` | archivos de más de 10 MB (también `1k-2m`) |
| `dm:7d` | modificados en los últimos 7 días (`2w`, `1m`) |
| `-草稿` | excluye lo que tenga esa palabra en la ruta |
| `proyectos/` | solo esa carpeta (barra final) |
| `content:发票` | solo texto de documentos, ignora nombres |

Varias palabras se combinan con AND y se tratan como frases literales. Las iniciales de pinyin funcionan para nombres chinos: `wx` encuentra 微信.

## Teclado

| Tecla | Acción |
|---|---|
| `Ctrl` dos veces | abrir la ventana mini desde cualquier lugar |
| `↑` `↓` | seleccionar |
| `Enter` | abrir |
| `Ctrl+Enter` | mostrar en la carpeta |
| `Ctrl+1` … `Ctrl+9` | abrir el resultado N |
| `Ctrl+S` | cambiar orden (relevancia / reciente / antiguo / mayor / nombre) |
| `Ctrl+F` | ir al buscador |
| `Esc` | limpiar / cerrar panel |

## Bandeja y ajustes

- **Bandeja**: búsqueda detallada · búsqueda mini · ajustes · acerca de · ayuda · comentarios · salir.
- **Ajustes**: inicio con Windows, atajo Ctrl doble, tema, idioma, alcance del índice, mantenimiento (actualizar, reconstruir nombres, autodiagnóstico), herramientas avanzadas.
- Cerrar la ventana solo la oculta; el programa sigue en la bandeja.

## Herramientas avanzadas

Están en **Ajustes → Avanzado** o **Más ajustes**; la búsqueda diaria funciona sin ellas.

- **Colecciones de índices (varias bases)**: varios índices independientes, cada uno con su base de datos y alcance. Puedes cambiar entre ellos o buscar en todos. Para buscar en una sola carpeta **no** hace falta crear otra base: escribe `D:\carpeta\ palabra`.
- **Búsquedas guardadas**: guarda una consulta frecuente (admite `D:\carpeta\`) con un nombre y ejecútala con un clic. Solo en tu equipo.
- **¿Por qué no lo encuentro?**: lista los archivos cuyo texto no se pudo analizar (cifrados, dañados, escaneos enormes) con el motivo y permite **Reintentar todo**.
- **Ir a la página del PDF**: cuando hay una coincidencia en texto de PDF, **Ir a página** abre el PDF en esa página. Los escaneos sin capa de texto no se pueden localizar así.
- **Copia de ajustes**: exporta/importa tema, idioma, alcance, colecciones y búsquedas guardadas. **No** incluye la base de datos ni la licencia; antes de importar se guarda una copia de los archivos anteriores.
- **Modo de compatibilidad (renderizado por software)**: actívalo si la ventana muestra bloques negros, pantalla blanca o fallos de dibujo; requiere reiniciar.
- **Ubicaciones de red (NAS / recursos compartidos)**: añade `\\NAS\share\folder` en el alcance. No se vigilan en tiempo real: pulsa **Actualizar** tras cambiar algo; la disponibilidad depende de tu licencia.

## OCR de documentos completos

La indexación normal hace OCR de las **6 primeras páginas** de un PDF escaneado (20 s por documento). Si necesitas buscar páginas posteriores, usa **Ajustes → Avanzado → Reconocer todo el documento escaneado**. Procesa página por página y escribe en el mismo índice; unos cientos de páginas pueden tardar minutos. El OCR es local, con modelos incluidos.

## Dónde están los datos

Todo junto al programa. Si esa carpeta es de solo lectura, se usa `%LOCALAPPDATA%\SecondBrain\data`.

- `brain.db` — el índice (nombres + texto)
- `scope.json` — carpetas indexadas
- `settings.json` — tema, idioma, atajos
- `apps.json` — entradas fijadas/ocultas

Para moverlo: cierra el programa, copia la carpeta entera y ejecuta el exe allí. Para desinstalar: usa el desinstalador o borra la carpeta.

## Privacidad

- El análisis, OCR e indexación se quedan en tu equipo. No se suben nombres de archivo ni texto.
- Conexiones: **Buscar actualizaciones**; **informes de error despersonalizados** (se guardan localmente y solo se envían si el desarrollador configuró un receptor; sin nombres ni texto; puedes previsualizar, exportar o desactivar el registro local); y la traducción que tú actives.
- El servicio HTTP escucha solo en `127.0.0.1` y valida `Host` / `Origin`. `/api/*` exige peticiones del mismo origen.
- Borrar `brain.db` elimina el índice por completo.

## Límites conocidos

- PDF escaneados: 6 primeras páginas por defecto; usa el OCR completo para el resto. La letra manuscrita o borrosa puede fallar.
- Los `.doc/.xls/.ppt/.wps` antiguos necesitan Office o WPS; sin ellos solo se buscan por nombre.
- Las carpetas no tienen «contenido», solo nombre y fecha.
- Las ubicaciones de red no se vigilan en tiempo real.
- Solo Windows.

## Línea de comandos

```bash
Memex.exe                     # abrir la ventana principal
Memex.exe invoice             # abrir con una consulta
Memex.exe --settings          # abrir ajustes
Memex.exe --mini              # abrir la ventana mini
Memex.exe --silent            # segundo plano, esperar Ctrl doble
Memex.exe --lang en invoice   # forzar interfaz inglesa (zh igual)
Memex.exe update              # escanear + indexar + limpiar
Memex.exe index scope.json    # solo índice de texto (reanudable)
Memex.exe search palabra [n] [ext] [ruta]
Memex.exe prune               # quitar entradas de archivos borrados
Memex.exe serve [puerto]      # solo interfaz web, 8765 por defecto
Memex.exe selftest            # autodiagnóstico con datos sintéticos
```

Parámetros de la URL: `?q=palabra`, `?panel=settings`, `?lang=zh|en`.

---

Para compilar desde el código, empaquetar y conocer las decisiones de diseño, consulta el `README.md` del repositorio.
