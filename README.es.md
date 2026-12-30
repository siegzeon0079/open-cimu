# open-cimu (`open-cimu`)

Inspector offline en Python puro y visualizador ISA-101.01 para esquematicos y proyectos PLC de CADe_SIMU (archivos `.cad` y sin extension).

[English](README.md) | Español

[![Versión](https://img.shields.io/badge/versi%C3%B3n-v0.9.16-2563EB)](https://github.com/siegzeon0079/open-cimu/releases/tag/v0.9.16)
[![CI](https://github.com/siegzeon0079/open-cimu/actions/workflows/ci.yml/badge.svg)](https://github.com/siegzeon0079/open-cimu/actions/workflows/ci.yml)
[![Pages](https://github.com/siegzeon0079/open-cimu/actions/workflows/pages.yml/badge.svg)](https://siegzeon0079.github.io/open-cimu/)
[![Python](https://img.shields.io/badge/python-%3E%3D3.11-3776AB)](https://www.python.org/)
[![Dependencias](https://img.shields.io/badge/dependencias-cero%20(stdlib)-16A34A)](#descripción-y-características-principales)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-0F172A)](LICENSE)

Demo en vivo (dossiers sintéticos): <https://siegzeon0079.github.io/open-cimu/>

---

## Descripción y Características Principales

- **Núcleo en Python Puro (`>=3.11`, sin dependencias):** Cero paquetes de terceros en tiempo de ejecución. Todo funciona localmente por CLI — los archivos nunca salen de su máquina.
- **Detección de Flujos CADe_SIMU:** Rastrea la cabecera `CADe_SIMU*` por magia de bytes en archivos `.cad` y sin extension, mas archivos contenedores `.zip` (recursivo hasta `MAX_ZIP_DEPTH = 3` con presupuesto acumulativo compartido de bytes descomprimidos). Varios flujos dentro de un mismo `.zip` forman un unico proyecto multihoja con ordenacion determinista de miembros.
- **Parser de Registros Clean-Room:** Tokenizador exacto de longitud variable para el flujo cp1252 de una sola linea — registros estandar de 25 tokens, registros de 26 tokens para cilindros neumaticos (`10500`/`10501`), tamano de hoja del trailer (`279x210`, `400x400`, ...) y metadatos del cajetin (fecha, titulo).
- **127 Codigos de Tipo Verificados:** Motores (`1002` CA, `1000` trifasico U1/V1/W1/PE, `1001` estrella-triangulo de 6 terminales, `1003` doble devanado U1..W2, `1004` rotor bobinado K/L/M, `1006` DC/imanes permanentes A1/A2, `1007` DC shunt con campo F1/F2), rieles y alimentaciones (`3008`/`3009`/`3000`/`3001`/`3002` PE/`3003`/`3010`, barras trifasicas `3004`/`3005`/`3007`/`3011`, transformador `3012`, fuentes DC `3013`/`3014`), cables y uniones (`4000`/`4001`/`4009`/`4010` PE/`4018`/`4019`), marcadores de terminal/conector (`4002` linea de enlace de conector, `4003`/`4004` marcadores de conector, `4011` bloque de terminales de 2 pines, `4012` marcador de etiqueta de terminal), contactos principales de contactores (`2000` bipolar, `2001`/`2008` tripolar, `2006` unipolar), fusibles y proteccion (`5000`/`5003` fusible, interruptores `6000`-`6003`/`6006`, `6007` rele termico, termomagneticos `6008`-`6010`), contactos auxiliares y temporizados (`7000`/`7001`/`7004`-`7007`/`7008`/`7009`), familia de sensores de proximidad/magneticos `75xx`, entradas de campo (`8000`/`8001`/`8004`/`8005` parada de emergencia/`8008`/`8009`/`8011`-`8014`/`8016`-`8018`/`8023`), salidas de campo (`9003`/`9008`/`9009`/`9013`, `9000` bobina de contactor, `9004`/`9005` bobinas temporizadas), puertas FBD (`10000`/`10010`), simbolos ladder (`10050`/`10051`/`10060`/`10061`/`10062`/`10066` TON, bloques temporizadores `10067`/`10068`/`10069` con base de tiempo + preset, contador `10063` R/C/D/Q), equipos de potencia (`1051` banco de resistencias, `1052` autotransformador, `1053`-`1055` generadores, `1057`/`1058` generadores DC/variadores, `1061` controlador de arranque), elementos GRAFCET IEC 60848 (`10100`-`10103`/`10106`/`10108`), modulos PLC (`10202` LOGO!, `10203` S7-1200, tiras de terminales `10204`/`10205` I0.x/Q0.x, `10206` modulo generico, IP en la cola del registro), cilindros neumaticos (`10500`/`10501`) y graficos/anotaciones no electricas (`1`-`6`, `8`, `20000`). Los codigos no mapeados degradan con elegancia conservando la geometria exacta, la etiqueta y las conexiones de red.
- **Netlist Electrica con Union-Find:** Extraccion de la netlist sobre extremos de cables, puntos de union (garantia de union-en-segmento para T-juntas ortogonales), abutments pin-a-pin coincidentes y geometria exacta de pines (incluidos extremos de cable que caen sobre el interior de otro cable sin punto de union explicito, y mapas multi-pin verificados para contactores, interruptores, motores, dispositivos de campo, bobinas, lamparas, sensores y barras de alimentacion), con los ids `net1`/`net2` declarados en el archivo como verificacion cruzada secundaria (los cables puerta-bobina no simulados pueden llevar `net_id = 0` y se recuperan geometricamente). Todas las aristas y referencias cruzadas se clavean por un indice secuencial de registro — `rec_id` no es unico en archivos reales.
- **Solver Booleano / ST de Rungs Ladder/FBD:** Cada bobina (`=`/`S`/`R`) se resuelve por retrotrazado estricto de derecha a izquierda a traves de contactos, puertas FBD y temporizadores TON hasta el riel `+24V`, con memoizacion, guarda de ciclos y un registro de manejadores de bloques para bloques futuros (`TOF`, `CTU`, `CTD`, `NOT`, `XOR`). La salida es texto ST / Booleano IEC 61131-3 deterministico, ordenado por posicion de bobina.
- **Referencia Cruzada E/S PLC y Neumatica:** Los terminales LOGO! y S7-1200 se trazan hasta los dispositivos de campo cableados y se referencian cruzadamente contra el uso de contactos y los accionadores de bobinas; los finales de carrera y solenoides se vinculan a sus cilindros neumaticos por subcampos de etiqueta (roles extender / retraer / retraido / extendido).
- **Secuencia de Movimiento Neumatica (C1.4):** Decodifica los modos de valvula de los cilindros (`0` = monoestable 3/2, `1` = monoestable 5/2, `6` = biestable 5/2) para evitar que campos residuales se vinculen como solenoides de retroceso, y simula las ecuaciones PLC resueltas con un evaluador Booleano seguro por descenso recursivo (cero `eval()`) para generar tablas limpias de movimiento `A+`/`A-` (normalizando guiones iniciales `-` en etiquetas IEC como `-A`), deteccion de ciclos y exportacion `sequence.csv` neutralizada contra formulas.
- **Motor de Lint Basado en Reglas (12 reglas):** Siete reglas de logica — entradas cableadas sin uso, salidas cableadas sin accionar, referencias de logica sin cablear, bobinas normales duplicadas, diferencias de mayusculas en etiquetas y solenoides compartidos entre cilindros — mas cinco reglas estructurales — pines flotantes (se excluyen graficos/anotaciones no electricos, marcadores GRAFCET y el elemento de panel 2D 8023), bobinas en cortocircuito (misma net o rung incondicional TRUE), rieles sin carga, etiquetas unicas duplicadas y colisiones de direcciones PLC — cada una una funcion independiente registrada en una tupla.
- **Esquematicos SVG con Temas:** Hojas completas con dimensiones reales, rieles de alimentacion y cables codificados por color, glifos IEC 60617 nítidos para cada codigo mapeado (contactos de palanca diagonal, cruces de disparo de interruptores, cabezas de sensores de proximidad en los modulos de simbolos puramente de presentacion `svg_iec.py` / `svg_iec_extra.py`, cilindros ISO 1219-1 con piston y vastago, temporizadores/contadores ladder IEC 61131-3, motores/generadores, pasos y transiciones GRAFCET IEC 60848 y bloques PLC extra en el modulo puramente de presentacion `svg_automation.py`) y cajas delimitadoras etiquetadas para codigos no mapeados — tokens CSS ISA-101 Oscuro/Claro en todo el render. La franja de titulo de 44px vive en su propio grupo `<g class="svg-hdr">`: recortada en la vista del dossier inline (la cabecera de la tarjeta ya muestra titulo, `Hoja N/M` y tamano) y restaurada en las exportaciones SVG/PNG independientes, con `width`/`height` crudos exactos a la geometria de hoja — y el contenido que desborda los limites declarados de la hoja expande automaticamente el `viewBox` (margenes de 14 unidades a la derecha / 6 unidades abajo, solo en el eje desbordado) para que nada se recorte nunca.
- **Tabla de Referencia Cruzada de Etiquetas (C2.2):** Indice puro `etiqueta -> nets -> componentes conectados` (`label_xref.py`) que agrupa reles/contactos multi-instancia sin distinguir mayusculas con ordenacion determinista, tarjeta filtrable DOM puro en `E/S del PLC`, conteo `xref labels` y exportacion `xref.csv` neutralizada contra formulas.
- **Agrupación BOM por Código de Tipo (C2.3):** Módulo puro `bom.py` que agrupa componentes por `type_code` con familia, descripción, cantidad, sin etiqueta y etiquetas únicas ordenadas (ordenado por `(-count, type_code)`), mostrado en la tarjeta `Resumen BOM por tipo` al inicio de la pestaña BOM y exportable mediante `bom_grouped.csv` neutralizado contra fórmulas.
- **Generación SVG IEC 61131-3 LAD/FBD (C3.1):** El módulo puro `logic_svg.py` convierte ecuaciones resueltas en SVGs LAD y FBD válidos en XML y con soporte de tema (franja de encabezado de `44px`, barras de contacto al ras, arcos `<path>` de bobina, cajas ISA-101 para `TON`/puertas, burbujas `<circle>` de inversión, sin puertas de 1 entrada redundantes), con selector `LAD | FBD` en la tarjeta de ecuaciones de `E/S del PLC`.
- **Exportación XML PLCopen TC6 0201 (C3.2):** El módulo puro `plcopen_xml.py` exporta rungs resueltos como XML PLCopen TC6 0201 válido con `localVars` `BOOL`/`TON` (direcciones `%IX`/`%QX` para E/S PLC mapeadas), cuerpo ST con comentarios de ida y vuelta, notas para rungs sin resolver, opción CLI `--plcopen-out` y botón `Descargar plcopen.xml` en Exportar.
- **Dossier HTML Interactivo ISA-101.01:** Diseno de 6 pestañas (`Esquemas`, `Componentes (BOM)`, `Netlist / Cables`, `E/S del PLC` + paneles de ecuaciones Booleanas/ST, Secuencia de Movimiento Neumatica y Referencia cruzada, `Diagnostico`, `Exportar` incl. `bom_grouped.csv`, `xref.csv` y `sequence.csv`), tarjetas de esquematico a borde completo con selector de zoom `Ajustar | 100%` y botones `Copiar PNG` / `Guardar PNG` / `Descargar SVG` (HiDPI 2×, franja de encabezado restaurada al exportar), selector de hoja localizado para proyectos ZIP multihoja (cambia todas las pestañas y los KPIs del encabezado), prefijos de net entre hojas (`S1:+24V`, ...), tema Claro/Oscuro, selector `EN | ES` con mensajes de lint localizados, selector de disposicion `Clásico | Compacto` con navegacion lateral y cuadricula de KPIs, cabecera meta CSP restrictiva y neutralizacion de inyeccion de formulas CSV en cada exportacion (los CSV multihoja agregan columna `sheet`; los listados ST reciben encabezados por hoja).
- **Seguridad y Proteccion:** Limites de recursos acotados (`limits.py`) contra bombas zip y conteos de registros desbocados, defensa contra rupturas de script en payloads JSON, neutralizacion de formulas CSV (`csv_safe_cell()`) e inspeccion local 100% de solo lectura.

---

## Matriz de Formatos Soportados

| Formato | Extension | Descripción | Estado `v0.9.16` |
| :--- | :--- | :--- | :--- |
| **Esquematico CADe_SIMU** | `.cad` | Flujo cp1252 de una linea `CADe_SIMU*` | Componentes, cables, nets, SVG y dossier completos |
| **Esquematico CADe_SIMU** | *(ninguna)* | Flujo sin extension (detectado por magia) | Componentes, cables, nets, SVG y dossier completos |
| **Archivo contenedor** | `.zip` | Archivo zip con archivos CADe_SIMU dentro | Recursivo (`MAX_ZIP_DEPTH = 3`) |

---

## Inicio Rapido

### CLI Local
```bash
open-cimu --version                    # open-cimu 0.9.16
open-cimu inspect ruta/proyecto.cad    # resumen legible (o archivo sin extension / .zip)
open-cimu inspect ruta/proyecto --json
open-cimu report ruta/proyecto.cad -o dossier.html --json-out project.json --csv-out bom.csv
```

Instalacion desde fuente (extras de dev para tests/lint):
```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
```

O ejecutar sin instalar nada:
```bash
PYTHONPATH=src python3 -m open_cimu inspect ruta/proyecto.cad
```

---

## Ecosistema de Companeros

| Repositorio | Plataforma Objetivo | Formatos |
| :--- | :--- | :--- |
| **[open-smc2](https://github.com/siegzeon0079/open-smc2)** | Omron Sysmac Studio | `.smc2` |
| **[open-awl](https://github.com/siegzeon0079/open-awl)** | Siemens STEP 7 (Clasico) | `.s7p`, `.zip` |
| **[open-zap](https://github.com/siegzeon0079/open-zap)** | Siemens TIA Portal | `.zap*`, `.ap*` |
| **[open-ab](https://github.com/siegzeon0079/open-ab)** | Rockwell / Allen-Bradley (Studio 5000, RSLogix 500, CCW, PanelView, PowerFlex) | `.ACD`, `.L5X`, `.L5K`, `.RSS`, `.ccwarc`, `.apa`, `.csf`, `.iuux` |
| **[open-loguito](https://github.com/siegzeon0079/open-loguito)** | Siemens LOGO!Soft Comfort | `.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`, `.zip` |
| **[open-cimu](https://github.com/siegzeon0079/open-cimu)** | **CADe_SIMU** | **`.cad`, sin extension, `.zip`** |

---

## Desarrollo y Verificacion

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q
.venv/bin/python3 -m open_cimu --version
git diff --check
```

- Prueba paralela del corpus local de muestras: `python scripts/test_samples.py -j 4` (`Samples/` es solo local y esta en `.gitignore` — nunca se suben archivos reales del corpus).
- [docs/CADESIMU_FORMAT.md](docs/CADESIMU_FORMAT.md) — disposicion del flujo clean-room, tokenizador de registros y catalogo de codigos de tipo.
- [docs/TODO.md](docs/TODO.md) — hoja de ruta.
- [docs/design_guidelines.md](docs/design_guidelines.md) — contrato de diseno ISA-101 / IEC bloqueado byte a byte (nunca se edita aqui).

---

## Avisos y Descargos de Responsabilidad

### Marca Registrada y No Afiliacion
`open-cimu` es un proyecto independiente de codigo abierto desarrollado mediante ingenieria inversa limpia (clean-room). CADe_SIMU es una herramienta de simulacion de esquematicos de terceros; este proyecto no esta afiliado, respaldado ni patrocinado por su autor. Todos los nombres de productos se usan unicamente con fines de identificacion.

### Ingenieria y Seguridad Industrial
Esta herramienta se proporciona **unicamente para inspeccion offline de solo lectura, documentacion y revision educativa**. **No** debe usarse como base unica para decisiones criticas de seguridad, puesta en marcha o modificacion de sistemas de control industrial en vivo. Verifique siempre la logica en el entorno de ingenieria oficial del fabricante antes de desplegar en hardware fisico.

### Clean-Room y Privacidad
`open-cimu` esta implementado en Python puro mediante analisis clean-room de estructuras de archivos publicas/de texto claro. Nunca modifica ni reguarda archivos del fabricante, aplica limites de recursos acotados contra archivos hostiles y se ejecuta 100% local con cero telemetria o subidas de archivos.

### Desarrollo Asistido por IA
Partes de este codigo, documentacion y suite de tests fueron desarrolladas con asistencia de codificacion por IA y revisadas, probadas y verificadas por el mantenedor.
