# LOGO!Soft Comfort Format Specification (`open-zba`)

Clean-room offline format reference derived strictly from `src/open_zba/`:
`limits.py`, `detector.py`, `javaser.py`, `redact.py`, `parser_lsc.py`,
`parser_lma.py`, `parser_network.py`, `lint.py`, and `render_hardware.py`.

---

## 1. Supported Containers & Magic Detection (`detector.py`)

`detect_bytes(data, path=...)` strips an optional 4-byte Java Object
Serialization header (`0xAC 0xED 0x00 0x05`) before checking container magic:

| Format ID | Extensions | Magic / Marker | Mode |
| --- | --- | --- | --- |
| `lsc` | `.lsc` | `body[:2] == 0x77 0x10` (cleartext) | Full offline parse |
| `lld` | `.lld` | `body[:2] == 0x77 0x10` + `LogoDrawingKOP` in `body[:4096]` (or `.lld` ext) | Full offline parse |
| `lsc` (protected) | `.lsc`, `.lld` | `body[:2] == 0x77 0x71` | Metadata-only + `OA004` |
| `lma` | `.lma` | XML root `<LOGO>` (substring `LOGO` in first 512 bytes) | Full offline parse |
| `lnp` / `mnp` | `.lnp`, `.mnp` | ZIP (`PK\x03\x04`) with `>= 1` `.lsc` and `<Project lscVersion="...">` XML | Full offline parse |
| `wrapper_zip` | `.zip` | ZIP containing `.lsc`/`.lld`/`.lma`/`.lnp`/`.mnp` without `<Project lscVersion>` | Unpacked safely |
| `unknown` | `.snp`, `.wnp`, other | No recognized marker in `detector.py` | Not implemented |

### Extended Header (`body[2:18]`)

For both `0x77 0x10` and `0x77 0x71`, `extract_extended_header()` unpacks four
big-endian signed 32-bit integers (`>4i`):

| Offset in `body` | Field | Validation |
| --- | --- | --- |
| `0..1` | Magic | `0x77 0x10` (cleartext) or `0x77 0x71` (protected) |
| `2..5` | `major` | `0 <= major <= 100` |
| `6..9` | `minor` | `0 <= minor <= 100` |
| `10..13` | `zoom_percent` | Raw integer |
| `14..17` | `figure_count` | Raw integer |

### Protection Cutoff (`0x77 0x71` → `OA004`)

- Checked strictly on `body[:2] == b"\x77\x71"` (never substring search).
- `ENCRYPTED_HEADER_OFFSET = 119`.
- Written when target hardware is **LOGO! 8.3, 8.4, or 9.0+**; target hardware
  **LOGO! 8.2 or earlier** writes cleartext `0x77 0x10`.
- `open-zba` intentionally does **not** decrypt bytes past offset 119. It emits
  diagnostic **`OA004`** with `metadata_only = True`, `version`, and
  `header_prefix_bytes = min(len(data), 119)`.

---

## 2. Safety Limits (`limits.py`)

All archive and stream readers enforce pure-stdlib upper bounds and raise
`LimitExceededError(ValueError)` on violation:

| Constant | Value | Scope |
| --- | --- | --- |
| `MAX_DECOMPRESSED_BYTES` | `128 MiB` | Per ZIP member, gzip, or zlib stream |
| `MAX_ZIP_TOTAL_BYTES` | `256 MiB` | Cumulative uncompressed bytes across ZIP |
| `MAX_ZIP_MEMBERS` | `10,000` | Non-directory member count |
| `MAX_ZIP_DEPTH` | `3` | Maximum nested ZIP recursion depth |
| `MAX_JSER_OBJECTS` | `200,000` | JavaSer v5 wire handle / object count |
| `MAX_JSER_ARRAY_LEN` | `100,000` | JavaSer v5 array length |
| `MAX_JSER_DEPTH` | `512` | JavaSer v5 structural nesting depth |
| `MAX_JSER_STRING_BYTES` | `16 MiB` | JavaSer v5 `TC_STRING` / `TC_LONGSTRING` |

XML parsing (`xml_io.py`) rejects `<!DOCTYPE` / `<!ENTITY` declarations via
`parse_xml_bytes_safe()`.

---

## 3. JavaSer v5 Stackless Reader (`javaser.py`)

`JavaSerReader` is a bounded, generator-driven (stackless heap trampoline)
clean-room reader for the Java Object Serialization Stream Protocol v5:

- Stream header: `STREAM_MAGIC = 0xACED`, `STREAM_VERSION = 0x0005`.
- Supported type codes: `TC_NULL (0x70)`, `TC_REFERENCE (0x71)`,
  `TC_CLASSDESC (0x72)`, `TC_OBJECT (0x73)`, `TC_STRING (0x74)`,
  `TC_ARRAY (0x75)`, `TC_CLASS (0x76)`, `TC_BLOCKDATA (0x77)`,
  `TC_ENDBLOCKDATA (0x78)`, `TC_RESET (0x79)`, `TC_BLOCKDATALONG (0x7A)`,
  `TC_EXCEPTION (0x7B)`, `TC_LONGSTRING (0x7C)`, `TC_PROXYCLASSDESC (0x7D)`,
  `TC_ENUM (0x7E)`.
- Wire handles start at `BASE_WIRE_HANDLE = 0x007E0000`.
- `parse_lsc_header_block(payload)` decodes the 16-byte `TC_BLOCKDATA` header
  tuple into `JSerHeader(major, minor, zoom_percent, figure_count)`.
- Output records use `JSerClassDesc`, `JSerEnum`, and `JSerObject`.

Using a heap stack avoids Python `RecursionError` on deeply nested real-world
`.lsc` / `.lld` object graphs without raising the interpreter recursion limit.

---

## 4. Credential Redaction (`redact.py`)

Mandatory redaction converts sensitive field values to `"<set>"` (non-empty) or
`"<none>"` (empty/None) across JSON, HTML, SVG, CSV, and logs:

- `EmailSetting.password`
- `DrawingProperties.fPassword`
- `WiringDiagram.fPassword`
- `Modular0.uploadPsw`

Embedded UDF extraction (`parser_lsc.py`) additionally omits `password`,
`encryptedPassword`, and `udfFilePath`.

---

## 5. `.lma` UDF XML Format (`parser_lma.py`)

- Root element: `<LOGO hardware="..." version="...">`.
- Each `<UDFBlock>` provides `guidValue`, `identifier`, `comments`, `version`,
  `blockNumber`, `inCounter`, `outCounter`, `validity`.
- `<Figure type="1" opcode="..." blockNumber="..." position="x,y">` stores
  block coordinates; `<Figure type="3" isBlockComment="true">` with `<Content>`
  stores block comments.
- `<Block>` elements contain `<InConnector opcode="..." blockNumber="..." index="..." negate="true|false">`
  edges (skipping sentinel sources `opcode` in `("", "255")` or `blockNumber` in
  `("", "-1")`) and `<Parameter>` tags (`On`, `Off`, `SV`, `T`).
- Missing `UDF_IN` (`16777216`) / `UDF_OUT` (`16777280`) nodes referenced by
  figures or edges are synthesized into the wired FBD diagram.

---

## 6. `.lnp` / `.mnp` Network Project ZIP (`parser_network.py`)

- ZIP container validated via `check_zip_limits(zf, depth=depth)` and bounded
  member reads (`MAX_ZIP_TOTAL_BYTES`).
- Requires a `<Project lscVersion="...">` XML manifest containing:
  - `<Device id name type dynamicConnectionNumber diagram>` with child
    `<NetworkInfo>` (`IP`, `Subnet`, `Gateway`) and `<Figure x y>`.
  - `<Connector>` attributes plus optional `<Points><Point x y/></Points>`.
- Each `.lsc` member is parsed via `parse_lsc_bytes()`; diagnostics (`OA004`),
  diagrams, VM mappings, history, and Ethernet connections are merged into the
  project dossier, and `io_summary` is recomputed when `hardware_profile` is
  present. Non-XML/non-`.lsc` companion files are skipped cleanly.

---

## 7. Hardware, VM, LCD & Lint Extraction (`parser_lsc.py`, `render_hardware.py`, `lint.py`)

- **Hardware & Ethernet:** Extracts `HardwareProfile` (model, family, IP, subnet,
  gateway, `cloud_enabled`, `io_summary`) and `EthernetConnection` transfers.
- **0BA8 VM & Modbus Reference (`render_hardware.py`):** Collapsible bilingual
  reference card covering fixed `0BA8` VM ranges starting at `V0–V850` (user VM),
  diagnostics, RTC, I/O/network areas, Modbus TCP ports, and S7 TSAP ranges.
- **LCD / Message Texts:** Extracts `MessageText` records (RTF converted via
  `rtf_to_plain_text()`), destination (`BM`, `TDE`, `BM+TDE`), web server flag,
  dynamic references, and backlight marker flags.
- **Embedded UDF Sub-Diagrams:** Extracts unique `DE.siemens.ad.udf.UDFBlock`
  definitions (`fInDeputies`, `fOutDeputies`, `children`, internal wires) into
  `dossier.diagrams` as `kind="udf"`, deduplicated by name and topology.
- **Static Lint (`lint.py`):** `OA010` warns when a diagram uses both `AI1`/`AI2`
  and `I7`/`I8`, or both `AI3`/`AI4` and `I1`/`I2` (shared on-board terminals on
  `12/24RCE` and `24CE` base modules).
