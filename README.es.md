# open-loguito (`open-zba`)

Inspector offline en Python puro y visualizador ISA-101.01 para Siemens LOGO!Soft Comfort (`.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`).

[English](README.md) | Español

[![Versión](https://img.shields.io/badge/versi%C3%B3n-v0.5.16-2563EB)](https://github.com/siegzeon0079/open-loguito/releases/tag/v0.5.16)
[![Python](https://img.shields.io/badge/python-%3E%3D3.11-3776AB)](https://www.python.org/)
[![Dependencias](https://img.shields.io/badge/dependencias-cero%20(stdlib)-16A34A)](#descripción-y-características-principales)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-0F172A)](LICENSE)
[![App Web en Vivo](https://img.shields.io/badge/app%20web-GitHub%20Pages-0EA5E9)](https://siegzeon0079.github.io/open-loguito/)

---

## Descripción y Características Principales

- **Núcleo en Python Puro (`>=3.11`, sin dependencias):** Cero paquetes de terceros en tiempo de ejecución. Funciona localmente por CLI o 100% del lado del cliente en el navegador mediante **Pyodide** (sin subir archivos — todo permanece en la RAM del navegador).
- **Inspección Offline Multiformato:** Analiza `.lsc` (FBD), `.lld` (KOP/LAD nativo), `.lma` (macros UDF), `.lnp`/`.mnp` (proyectos de red) y archivos `.zip` contenedores (hasta `MAX_ZIP_DEPTH = 3`).
- **Visualizadores ISA-101.01 e IEC 61131-3:**
  - Diseño SVG FBD con coordenadas reales, anchos de caja adaptativos, corredores de bus sin obstáculos, separación de `96px` en conectores cortados y soporte para mega-diagramas de hasta `16384px`.
  - **Modo Redes FBD Divididas (`FBD | Redes | LAD`):** Divide automáticamente hojas FBD grandes (`>= 40` bloques) en tarjetas numeradas compactas ordenadas por profundidad topológica.
  - **Traductor Clean-Room FBD -> IEC 61131-3 LAD** y reducción nativa **KOP (`.lld`) -> IEC LAD**.
- **Dossier HTML Interactivo ISA-101.01:** Barra de 6 pestañas (`Bloques y Diagramas`, `Tabla de Símbolos`, `Referencias Cruzadas`, `Lint`, `Hardware`, `Exportar`), Explorador de Bloques, tema Claro/Oscuro, selector `EN | ES`, densidad `Clásico | Compacto` con persistencia en `localStorage`, zoom `Ajustar | 100%` y exportación PNG HiDPI `2x` (`Guardar PNG` / `Copiar PNG`).
- **Seguridad y Protección:** Límites acotados para zip/zlib/JavaSer (`limits.py`), rechazo de XML con `DOCTYPE`/XXE (`xml_io.py`) y redacción obligatoria de credenciales (`<set>` / `<none>` únicamente).

---

## Matriz de Formatos Soportados y Protegidos

| Formato | Extensión | Descripción | Estado `v0.5.16` |
| :--- | :--- | :--- | :--- |
| **LOGO! FBD** | `.lsc` | Texto claro `0x77 0x10` (destino LOGO! 8.2 o anterior) | FBD, Redes e IEC LAD completos |
| **LOGO! KOP / LAD** | `.lld` | Texto claro `0x77 0x10` Escalera nativa | KOP nativo e IEC LAD completos |
| **`.lsc` / `.lld` Protegido** | `.lsc`, `.lld` | `0x77 0x71` (destino LOGO! 8.3 / 8.4 / 9.0+) | Solo metadatos (`OA004`) |
| **Macro UDF** | `.lma` | Bloque de función definida por el usuario en XML | SVG UDF, E/S y pines completos |
| **Proyecto de Red** | `.lnp`, `.mnp` | Contenedor ZIP (XML `<Project>` + diagramas) | Topología + diagramas completos |
| **Archivo Contenedor** | `.zip` | Archivo comprimido con proyectos LOGO! | Recursivo (`MAX_ZIP_DEPTH = 3`) |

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
open-zba report ruta/al/proyecto.lsc -o dossier.html
```

---

## Ecosistema Hermano

| Repositorio | Plataforma Destino | Formatos |
| :--- | :--- | :--- |
| **[open-smc2](https://github.com/siegzeon0079/open-smc2)** | Schneider Electric EcoStruxure Machine Expert - Basic | `.smbp` |
| **[open-awl](https://github.com/siegzeon0079/open-awl)** | Siemens STEP 7 Classic (S7-300/400) | `.zip`, `.s7p`, `.awl` |
| **[open-zap](https://github.com/siegzeon0079/open-zap)** | Siemens TIA Portal (S7-1200/1500) | `.zap*`, `.ap*` |
| **[open-ab](https://github.com/siegzeon0079/open-ab)** | Rockwell Automation Studio 5000 / RSLogix / CCW / PanelView | `.acd`, `.l5x`, `.l5k`, `.rss`, `.ccwarc`, `.apa`, `.mer` |
| **[open-loguito](https://github.com/siegzeon0079/open-loguito)** | **Siemens LOGO!Soft Comfort** | **`.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`** |

---

## Desarrollo y Verificación

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q
.venv/bin/python3 scripts/visual_verify.py
.venv/bin/python3 scripts/smoke_test.py
```

---

## Avisos y Descargos de Responsabilidad

### Marcas Comerciales y No Afiliación
`open-loguito` (`open-zba`) es un proyecto independiente de código abierto desarrollado en sala limpia (*clean-room*). Siemens, LOGO! y LOGO!Soft Comfort son marcas registradas de Siemens AG. Este proyecto no está afiliado, respaldado ni patrocinado por Siemens AG.

### Ingeniería y Seguridad Industrial
Esta herramienta se proporciona únicamente para **inspección offline de solo lectura, documentación y revisión educativa**. **No** debe utilizarse como única base para decisiones críticas de seguridad, puesta en marcha o modificación de sistemas de control industrial en vivo. Verifica siempre la lógica en el entorno oficial de ingeniería del fabricante antes de desplegar en hardware físico.

### Sala Limpia y Privacidad
`open-loguito` está implementado en Python puro mediante análisis *clean-room* de estructuras públicas/en texto claro. Nunca descifra ni elude contenedores protegidos `0x77 0x71` (`OA004`), redacta automáticamente contraseñas almacenadas (`<set>` / `<none>`) y se ejecuta 100% localmente en CLI o en la RAM del navegador sin telemetría ni subida de archivos.

### Desarrollo Asistido por IA
Partes de este código fuente, documentación y conjunto de pruebas fueron desarrolladas con asistencia de codificación por IA y revisadas, probadas y verificadas por el mantenedor.
