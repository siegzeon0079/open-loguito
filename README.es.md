# open-loguito (`open-zba`)

**Inspector offline clean-room para archivos de Siemens LOGO!Soft Comfort (`.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`).**

*Solo Python `>=3.11` stdlib puro · Cero dependencias en tiempo de ejecución · Licencia MIT · Sin software del fabricante.*

---

## Formatos Soportados

| Formato | Extensión | Descripción | Estado `v0.3.0` |
| :--- | :--- | :--- | :--- |
| Diagrama FBD LOGO! | `.lsc` | JavaSer v5 en texto claro (`0x77 0x10`) | Parser completo + HTML/SVG ISA-101.01 |
| Diagrama LAD LOGO! | `.lld` | JavaSer v5 en texto claro (`0x77 0x10`, `LogoDrawingKOP`) | Parser completo + HTML/SVG ISA-101.01 |
| LOGO! v8.4 / v9.0 Extendido | `.lsc` | Encabezado cifrado (`0x77 0x71`) | Solo metadatos `(major, minor)` + tarjeta `OA004` (nunca se descifra) |
| XML UDF LOGO! | `.lma` | XML plano (`<LOGO ...>`) | Parser completo UDF + reporte SVG/HTML |
| Proyecto de Red LOGO! | `.lnp` / `.mnp` | ZIP con `.lsc` + `<Project lscVersion="...">` | Parser de red + topología SVG/HTML |
| Archivo Mixto | `.zip` | Paquete con archivos LOGO! + documentos (p. ej. `.pdf`) | Detectado como `wrapper_zip` (omite adjuntos) |

---

## Instalación

```bash
pip install -e ".[dev]"
```

## Inicio Rápido

```bash
open-zba --version
open-zba inspect project.lsc
open-zba inspect project.lsc --json
open-zba report project.lsc -o report.html --svg-dir svgs/
```

---

## Disclaimers & Notices

### Trademark & Non-Affiliation
`open-loguito` / `open-zba` es un proyecto independiente de código abierto desarrollado por la comunidad. **No** está afiliado, respaldado ni patrocinado por Siemens AG. Siemens, LOGO! y LOGO!Soft Comfort son marcas comerciales o registradas de Siemens AG. Todos los nombres de productos se utilizan únicamente con fines descriptivos de interoperabilidad técnica.

### Engineering & Industrial Safety
Esta herramienta se proporciona únicamente para **inspección y documentación offline de solo lectura**. **No** confíe exclusivamente en su salida para poner en marcha, modificar o verificar sistemas de control industrial críticos para la seguridad. Valide siempre la lógica de control con la suite oficial del fabricante e ingenieros de automatización calificados.

### Clean-Room & Privacy
Este repositorio es una implementación clean-room bajo licencia MIT construida sin binarios del fabricante, bibliotecas propietarias ni claves de descifrado. Los archivos cifrados `0x77 0x71` (LSC v8.4/v9.0) **nunca** se descifran; solo se lee el encabezado `(major, minor)` y se emite una advertencia `OA004`. Los campos sensibles de credenciales (`EmailSetting.password`, `DrawingProperties.fPassword`, `WiringDiagram.fPassword`, `Modular0.uploadPsw`) se redactan siempre como `<set>` o `<none>`.

### AI-Assisted Development
Partes de este código fuente, la suite de pruebas y la documentación fueron elaboradas con asistencia de IA y revisadas bajo estrictas restricciones clean-room, stdlib puro y pruebas automatizadas.
