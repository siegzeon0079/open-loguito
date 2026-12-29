# Architecture (`open-loguito` / `open-zba`)

## Overview
`open-loguito` is a pure-stdlib Python `>=3.11` clean-room offline inspector for Siemens LOGO!Soft Comfort project archives (`.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`).

## Module Layout (`src/open_zba/`)
- **`limits.py`**: DoS hardening bounds aligned with `open-ab`, `open-awl`, `open-zap`, and `open-smc2`, including a shared cumulative `MAX_ZIP_TOTAL_BYTES` budget for wrapper/nested ZIP reads, plus JavaSer v5 limits (`MAX_JSER_OBJECTS`, `MAX_JSER_ARRAY_LEN`, `MAX_JSER_DEPTH = 512`, `MAX_JSER_STRING_BYTES`).
- **`diagnostics.py`**: Structured `Diagnostic` records and `OA004` encrypted-archive warnings.
- **`redact.py`**: Mandatory credential redaction (`<set>` / `<none>`) with case-insensitive secret-token matching (`password`, `psw`, `passwd`, `secret`, `token`, `accesskey`) applied recursively across mappings and lists.
- **`xml_io.py`**: Safe stdlib XML loader normalizing BOM/UTF-16/UTF-32 bytes and rejecting DTD/ENTITY declarations via pre-scan plus expat `StartDoctypeDeclHandler` / `EntityDeclHandler`.
- **`model.py`**: Unified pure-stdlib domain model (`ProjectDossier`, `Diagram`, `BlockNode`, `ConnectionEdge`, `CommentNote`, `TimerParam`, `CounterParam`, `PidParam`, `MessageText`, `VmMapping`, `UdfBlock`, `NetworkDevice`, `DrawingHistoryEntry`) with `_json_safe()` serialization.
- **`javaser.py`**: Bounded Java Serialization v5 stream reader supporting full cleartext `.lsc`/`.lld` streams to EOF (optional `0xACED 0x0005` header, `TC_PROXYCLASSDESC`, `TC_ENUM`, `Hashtable`, `ArrayList`, `Vector`, `Date`).
- **`detector.py`**: Magic-byte and structure classifier for cleartext `0x77 0x10` (`.lsc` / `.lld`), encrypted `0x77 0x71` (`OA004`, metadata-only), plain XML `.lma`, ZIP-based `.lnp`/`.mnp` network projects, and mixed `wrapper_zip` bundles.
- **`parser_lsc.py`**: Full `.lsc`/`.lld` extractor and metadata-only `0x77 0x71` handler.
- **`parser_lma.py`**: `.lma` UDF XML extractor.
- **`parser_network.py`**: Bounded `.lnp`/`.mnp` network ZIP extractor skipping non-LOGO! companion entries cleanly.
- **`render_svg.py`**: ISA-101.01 / IEC 61131-3 SVG renderers for FBD (`.lsc`), KOP/LAD (`.lld`), UDF (`.lma`), network topology (`.lnp`/`.mnp`), and `OA004` metadata-only fallback cards.
- **`fbd_to_lad.py`**: Clean-room FBD/KOP -> IEC 61131-3 LAD lowering.
- **`fbd_to_st.py`**: Clean-room FBD/KOP/UDF -> IEC 61131-3 Structured Text lowering (`lower_diagram_to_st`, `export_project_st`) with deterministic declarations, FB instances, and natural numeric symbol sorting.
- **`render_html.py`**: Self-contained single-file ISA-101.01 HTML dossier generator (offline-safe, Light/Dark, Classic/Compact, EN/ES, per-diagram `FBD | Networks | LAD | ST` views, `hardware.csv` + `dossier.json` exports).
- **`cli.py`**: `open-zba` command-line entrypoint (`--version`, `inspect <path> [--json]`, `report <path> -o <out.html> [--svg-dir <dir>] [--st-out <path>]`).
- **`web/` & `scripts/`**: Offline GitHub Pages 3-part shell (`index.html`, `styles.css`, `app.js`), 5 synthetic demos (`build_demos.py`), pure-stdlib headless Chromium CDP verifier (`visual_verify.py`), and HTTP smoke test (`smoke_test.py`).

## Clean-Room Technical Notes (`v0.5.x`–`v0.6.4`)

### Protection Cutoff (`0x77 0x10` vs `0x77 0x71` / `OA004`)
- Target hardware **`LOGO! 8.2` or earlier** writes cleartext `0x77 0x10` (even when saved from LOGO!Soft Comfort v9.0).
- Target hardware **`LOGO! 8.3` / `8.4` / `9.0`+** writes protected `0x77 0x71` past offset 119; `open-zba` extracts only `(major, minor, zoom_percent, figure_count)` from `body[2:18]` and emits **`OA004`** (metadata-only by design; never decrypts or bypasses vendor protection).
- Detection uses a strict `body[:2] == b"\x77\x71"` prefix check (after optional `0xACED 0x0005` JavaSer header) — never substring search, avoiding false positives from `uploadPsw` + `TC_REFERENCE` byte sequences.

### Native KOP (`.lld`) Object Model (`DE.siemens.ad.kop.*`)
- Native LOGO!Soft Comfort Ladder (`.lld`) diagrams serialize `DE.siemens.ad.kop.*` classes:
  - `LeftPowerRailBlock` → normalized to `POWER_RAIL` (left power rail root; never emitted as a coil).
  - `ContactBlock` / `NegativContactBlock` → normalized to `CONTACT` / `NC_CONTACT` (avoiding truncated `NEGATIVCONTA` opcodes). Operands are resolved by tracing `fValueSourceInConnector.fPreviousConnector.fOwner` (or `fPreviousConnectors[0].fOwner`) back to `InputBlock` (`I*`), `OutputBlock` (`Q*`), `MarkerBlock` (`M*`), `CoilBlock` (following `fReferencedOutputBlock`), timers (`T*`), and counters (`C*`), falling back to `fNumberPrefix` + `lastNumberString` when non-`?`.
  - `CoilBlock` → normalized to `COIL`, resolving its real output/marker operand from `fReferencedOutputBlock` instead of emitting `?0`.
  - `AnalogContactBlock` / `AnalogCoilBlock` → normalized to `ANALOG_CONTACT` (source-only) / `ANALOG_COIL` (resolved via `_resolve_kop_operand()`).
- Duplicate KOP block IDs are disambiguated deterministically, and `fbd_to_lad.py` dispatches any diagram containing `POWER_RAIL`, `CONTACT`, `NC_CONTACT`, or `COIL` to `_lower_kop_to_lad()`, walking upstream power-flow edges into series contacts and parallel `OR` branches while breaking feedback cycles safely via contact references. `render_dossier_views()` renders native `.lld` diagrams directly through `render_lad_networks_svg()` with an `LAD | FBD` toggle.

### `.lma` Cleartext XML UDF Format
- `.lma` User-Defined Function macros are cleartext XML files parsed by `parser_lma.py`:
  - Numeric opcode map (`_LMA_OPCODE_MAP`): `1`=`AND`, `2`=`NAND`, `3`=`OR`, `33`=`TON`, `37`=`RS`, `43`=`CTUD`, `16777216`=`UDF_IN` (source-only), `16777280`=`UDF_OUT` (coil sink); `255` / `-1` denote unconnected pins. Non-numeric opcode strings are preserved as-is.
  - `<InConnector negate="...">` edges (including orphan `<InConnector>` siblings), `<Figures>` `(x, y)` coordinates, `<Figure type="3" isBlockComment="true">` comments, and `<Parameter>` scalar tags are extracted into a full wired `Diagram(kind="fbd", ...)`, lowering cleanly to both FBD and IEC 61131-3 LAD.

### JavaSer Parameter Attachment & Quirks
- **Parameter attachment:** `CounterBlock`, `AmplifierBlock`, `PIDBlock`, `AnalogTriggerBlock`, `AnalogComparatorBlock`, `AnalogMuxBlock`, `AnalogMathsBlock`, and `OnDelayBlock` attach their `*Parameter` object on `fInConnectors[i].fParameter` (not `fBlock.fParameter`). `ClockBlock` attaches `ClockParameter` on `fBlock.fClockParameter` (`ClockParameter.fCam` → `CamParameter[]` day modes + `ClockHours` `fOnTime`/`fOffTime`).
- **Wrapped values:** `CounterParameter.fOn`/`fOff` wrap values in `IntegerOrBlockReference`; analog blocks use `AnalogOrBlockReference` / `*ValueProperties`; timers use `HighResolutionTime`, `TimeUnit`, or `Reference` (`fTimeUnit`).
- **Quirks guarded:**
  - `SimulationParameter` / `CommentParameter` are `JSerObject` wrappers — `_as_str()` only accepts scalar primitives or explicitly unwrapped text fields (`iso`, `fText`, `fWholeText`, `fLineText`), never calling `str(obj)`. `_esc()` in `render_svg.py` and `render_html.py` enforces an additional guard against non-scalars and literal `"JSerObject("` strings.
  - Cyclic `JSerObject` graphs are handled via `_safe_scalar()` and a stackless depth-bounded JavaSer heap trampoline + cycle-safe `_json_safe()`.
  - Duplicate `blk.id` entries are deduplicated via `seen_drawn_ids` in `_layout_and_draw_fbd_fragment()`.
  - 160-block mega-diagrams use `MAX_CANVAS_WIDTH = 16384`, `MAX_CANVAS_HEIGHT = 16384`, horizontal & vertical cascade de-overlap, and `_pick_clear_channel()` inter-row detouring.
  - Empty `.mnp`/`.lnp` placeholder diagrams are skipped cleanly.

### Visualizers & Split Modes
- **Real-coordinate FBD:** Adaptive box widths (`124px` / `152px` / `180px`), true rendered box heights (`74px` / `82px`), stage X-clearance (`>= 44px`), `96px` cut-connector stub clearance, obstacle-free vertical fan-out trunks, and always-visible I/O terminal addresses (`AI1 · SENSOR`, `AQ1 · VALVE`).
- **Compact Split FBD Networks (`FBD | Networks | LAD`):** For `>= 40`-block sheets with `>= 2` networks, `partition_fbd_networks()` cuts `is_cut=True` edges and clones source-only hubs per card, while `_pack_network_diagram_compact()` packs each card left-to-right by topological depth (`row_pitch = block_h + 24px`, `col_gap = 64px` or `96px`).
- **IEC 61131-3 LAD Lowering:** `fbd_to_lad.py` lowers `134/134` cleartext corpus diagrams and `12/12` `.lma` UDFs cleanly.
- **IEC 61131-3 Structured Text (`ST`) View & Export (`v0.6.4`):** `fbd_to_st.py` lowers FBD, KOP/LAD, and `.lma` UDF diagrams into deterministic ST with `PROGRAM` / `FUNCTION_BLOCK` headers, typed `VAR_INPUT` / `VAR_OUTPUT` / `VAR` sections, timer/counter/analog calls, KOP FB-instance contact references (`T1.Q`, `C2.QU`), numeric `.lma` pin default mapping, and natural numeric symbol ordering (`I1`, `I2`, … `I10`). Timer presets normalize colon-formatted LOGO! values (`MM:SS` / `HH:MM:SS`) into valid IEC `TIME` literals, preserve valid unit literals (`2.0s`, `T#2.0s`, `500ms`), and fall back to `T#0s` for non-literal references. `render_html.py` pairs every diagram card with `lower_diagram_to_st()` behind an `ST` toggle and ISA-101 `<pre><code>` code well (`Copy ST` / `Download .st`). `open-zba report --st-out <path>` and the Pyodide Export dropdown both use `export_project_st()`.
