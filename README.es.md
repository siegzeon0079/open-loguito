# open-loguito (`open-zba`)

> **Desarrollo temprano (0.x):** Este proyecto está en una etapa temprana de desarrollo. Las funciones y las interfaces pueden cambiar entre versiones.

Inspector offline en Python puro y visualizador ISA-101.01 para Siemens LOGO!Soft Comfort (`.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`).

[English](README.md) | Español

[![Versión](https://img.shields.io/badge/versi%C3%B3n-v0.10.1-2563EB)](https://github.com/siegzeon0079/open-loguito/releases/tag/v0.10.1)
[![Python](https://img.shields.io/badge/python-%3E%3D3.11-3776AB)](https://www.python.org/)
[![Dependencias](https://img.shields.io/badge/dependencias-cero%20(stdlib)-16A34A)](#descripción-y-características-principales)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-0F172A)](LICENSE)
[![App Web en Vivo](https://img.shields.io/badge/app%20web-GitHub%20Pages-0EA5E9)](https://siegzeon0079.github.io/open-loguito/)

---

## Descripción y Características Principales

![Interfaz web ISA-101.01 de open-loguito mostrando el diagrama FBD Pump Control en modo claro](docs/assets/isa101_web_ui.png)

| Vista Previa de Mensajes LCD / TDE (Claro) | Proyecto de Red y Topología (Oscuro) |
| --- | --- |
| ![Vista previa LCD BM/TDE de texto de mensaje LOGO! renderizada por open-loguito](docs/assets/isa101_lcd_preview.png) | ![Proyecto de red en modo oscuro de open-loguito mostrando topología Ethernet y lógica FBD](docs/assets/isa101_hardware_dark.png) |

- **Núcleo en Python Puro (`>=3.11`, sin dependencias):** Cero paquetes de terceros en tiempo de ejecución. Funciona localmente por CLI o 100% del lado del cliente en el navegador mediante **Pyodide** (sin subir archivos — todo permanece en la RAM del navegador).
- **Inspección Offline Multiformato:** Analiza `.lsc` (FBD), `.lld` (KOP/LAD nativo), `.lma` (macros UDF), `.lnp`/`.mnp` (proyectos de red) y archivos `.zip` contenedores (hasta `MAX_ZIP_DEPTH = 3`).
- **Visualizadores ISA-101.01 e IEC 61131-3:**
  - Diseño SVG FBD con coordenadas reales, anchos de caja adaptativos, corredores de bus sin obstáculos, separación de `96px` en conectores cortados y soporte para mega-diagramas de hasta `16384px`.
  - **Modo Redes FBD Divididas (`FBD | Redes | LAD`):** Divide automáticamente hojas FBD grandes (`>= 40` bloques) en tarjetas numeradas compactas ordenadas por profundidad topológica.
  - **Traductor Clean-Room FBD -> IEC 61131-3 LAD** y reducción nativa **KOP (`.lld`) -> IEC LAD**.
  - **Structured Text (`ST`) IEC 61131-3:** Reducción determinista de FBD/LAD/UDF con vista `ST` por diagrama (`Copiar ST` / `Descargar .st`) y exportación `.st` del proyecto (`--st-out` en CLI, `Exportar ST IEC (.st)` en la app web).
- **Simulador PLC Interactivo en el Navegador:** Motor JS modular de 3 capas sin dependencias (`web/sim_core.js`, `web/sim_adapter_logo.js`, `web/sim_panel.js`) ejecutado 100% en el navegador con `Ejecutar`/`Pausar`/`Paso`/`Reiniciar`, controles autogenerados `I`/`C`/`F`/`AI`/`Q`/`AQ`/`M`, resaltado en vivo de flujo de energía FBD/LAD, vista previa LCD de Textos de Mensaje + retroiluminación `M25`/`M28`/`M29` con glifos `↑↓←→`, simulación `IN`/`OUT` de UDF `.lma` independientes y alcance al diagrama activo para archivos multidiagrama `.zip`/`.lnp`.
- **Dossier HTML Interactivo ISA-101.01:** Barra de 7 pestañas (`Bloques y Diagramas`, `Textos de Mensaje (LCD / TDE)`, `Tabla de Símbolos`, `Referencias Cruzadas`, `Lint`, `Hardware`, `Exportar`), Explorador de Bloques, tema Claro/Oscuro, selector `EN | ES`, densidad `Clásico | Compacto` con persistencia en `localStorage`, selector por diagrama `FBD | Redes | LAD | ST | IL` (+ `SFC (Inferido)` condicional), zoom `Ajustar | 100%` y exportación PNG HiDPI `2x` (`Guardar PNG` / `Copiar PNG`).
- **Seguridad y Protección:** Límites acotados para zip/zlib/JavaSer con presupuesto acumulativo compartido de descompresión ZIP (`limits.py`), defensa contra DTD/entidades XML UTF-16/UTF-32 y rechazo XXE (`xml_io.py`), redacción recursiva de secretos (`<set>` / `<none>` únicamente), neutralización de inyección de fórmulas CSV y aislamiento mediante iframe sandboxed + CSP.

---

## Matriz de Formatos Soportados y Protegidos

| Formato | Extensión | Descripción | Estado `v0.10.1` |
| :--- | :--- | :--- | :--- |
| **LOGO! FBD** | `.lsc` | Texto claro `0x77 0x10` (destino LOGO! 8.2 o anterior) | FBD, Redes, IEC LAD, ST, IL y simulación en vivo |
| **LOGO! KOP / LAD** | `.lld` | Texto claro `0x77 0x10` Escalera nativa | KOP nativo, IEC LAD, ST, IL y simulación en vivo |
| **`.lsc` / `.lld` Protegido** | `.lsc`, `.lld` | `0x77 0x71` (destino LOGO! 8.3 / 8.4 / 9.0+) | Solo metadatos (`OA004`) |
| **Macro UDF** | `.lma` | Bloque de función definida por el usuario en XML | SVG UDF, E/S, pines, ST, IL y simulación `IN`/`OUT` |
| **Proyecto de Red** | `.lnp`, `.mnp` | Contenedor ZIP (XML `<Project>` + diagramas) | Topología, diagramas, ST, IL y simulación por diagrama activo |
| **Archivo Contenedor** | `.zip` | Archivo comprimido con proyectos LOGO! | Recursivo (`MAX_ZIP_DEPTH = 3`) y simulación por diagrama activo |

> [!NOTE]
> **Corte LOGO! 8.2 vs 8.3/8.4/9.0+ (`OA004`):** LOGO!Soft Comfort v8.3/v8.4/v9.0 escribe contenedores protegidos `0x77 0x71` cuando el hardware destino es **LOGO! 8.3+**. `open-loguito` extrae únicamente la cabecera en texto claro `(major, minor, zoom_percent, figure_count)` y emite `OA004` — **nunca** intenta descifrar ni eludir la protección del fabricante.
>
> **Consejo:** Si tienes un proyecto propio guardado para LOGO! 8.3+ y deseas inspeccionarlo offline por completo, ábrelo en LOGO!Soft Comfort, cambia el hardware destino a **LOGO! 8.2** (o anterior) y guarda una copia.

---

## Inicio Rápido

### App Web en Vivo (Sin Instalación)
Abre **[https://siegzeon0079.github.io/open-loguito/](https://siegzeon0079.github.io/open-loguito/)** y arrastra cualquier archivo `.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp` o `.zip` directamente en la Zona de Carga.

### CLI Local
```bash
git clone https://github.com/siegzeon0079/open-loguito.git
cd open-loguito
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

open-zba --version
open-zba inspect ruta/al/proyecto.lsc
open-zba report ruta/al/proyecto.lsc -o dossier.html --st-out programa.st
```

---

## Ecosistema Hermano

| Repositorio | Plataforma Destino | Formatos |
| :--- | :--- | :--- |
| **[open-smc2](https://github.com/siegzeon0079/open-smc2)** | Omron Sysmac Studio | `.smc2` |
| **[open-awl](https://github.com/siegzeon0079/open-awl)** | Siemens STEP 7 (Classic) | `.s7p`, `.zip` |
| **[open-zap](https://github.com/siegzeon0079/open-zap)** | Siemens TIA Portal | `.zap*`, `.ap*` |
| **[open-ab](https://github.com/siegzeon0079/open-ab)** | Rockwell / Allen-Bradley (Studio 5000, RSLogix 500, CCW, PanelView, PowerFlex) | `.ACD`, `.L5X`, `.L5K`, `.RSS`, `.ccwarc`, `.apa`, `.csf`, `.iuux` |
| **[open-loguito](https://github.com/siegzeon0079/open-loguito)** | **Siemens LOGO!Soft Comfort** | **`.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`, `.zip`** |

---

## Desarrollo y Verificación

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q
node --test tests/test_sim_core.mjs
.venv/bin/python3 scripts/visual_verify.py
.venv/bin/python3 scripts/smoke_test.py
```

- Pruebas paralelas de corpus local: `python scripts/test_samples.py` (admite `-j`/`--workers` y `--sim` opcional para pruebas de humo de simulación Node de 5×50 ms; `Samples/` es solo local y está en `.gitignore`).

- [docs/architecture.md](docs/architecture.md) — arquitectura del pipeline, decodificadores y renderizado multivista.
- [docs/SIM_ARCHITECTURE.md](docs/SIM_ARCHITECTURE.md) — arquitectura modular del simulador en 3 capas (`SimProgramIR`, `PlcSimEngine`, adaptadores por fabricante y panel UI reutilizable).
- [docs/LOGO_FORMAT.md](docs/LOGO_FORMAT.md) — especificación *clean-room* de contenedores, JavaSer v5, `0x77 0x71` (`OA004`) y formatos `.lsc`/`.lld`/`.lma`/`.lnp`/`.mnp`.
- [docs/LOGO_PROGRAMMING_GUIDE.md](docs/LOGO_PROGRAMMING_GUIDE.md) — códigos de operación LOGO!, decodificación de parámetros, levas `CLOCK`, UDFs y mapeo de vistas `FBD`/`LAD`/`ST`/`IL`/`SFC`.

---

## Avisos y Descargos de Responsabilidad

### TAL CUAL / Sin garantía
Este software se proporciona **TAL CUAL**, sin garantías de ningún tipo, expresas o implícitas, incluidas las garantías de idoneidad para un propósito particular y comerciabilidad.

### Marcas Comerciales y No Afiliación
`open-loguito` (`open-zba`) es un proyecto independiente de código abierto desarrollado en sala limpia (*clean-room*). Siemens, LOGO! y LOGO!Soft Comfort son marcas registradas de Siemens AG. Este proyecto no está afiliado, respaldado ni patrocinado por Siemens AG.

### Ingeniería y Seguridad Industrial
Esta herramienta se proporciona únicamente para **inspección offline de solo lectura, documentación y revisión educativa**. **No** debe utilizarse como única base para decisiones críticas de seguridad, puesta en marcha o modificación de sistemas de control industrial en vivo. Verifica siempre la lógica en el entorno oficial de ingeniería del fabricante antes de desplegar en hardware físico.

### Sala Limpia y Privacidad
`open-loguito` está implementado en Python puro mediante análisis *clean-room* de estructuras públicas/en texto claro. Nunca descifra ni elude contenedores protegidos `0x77 0x71` (`OA004`), redacta automáticamente contraseñas almacenadas (`<set>` / `<none>`) y se ejecuta 100% localmente en CLI o en la RAM del navegador sin telemetría ni subida de archivos.

### Desarrollo Asistido por IA
Partes de este código fuente, documentación y conjunto de pruebas fueron desarrolladas con asistencia de codificación por IA y revisadas, probadas y verificadas por el mantenedor.
