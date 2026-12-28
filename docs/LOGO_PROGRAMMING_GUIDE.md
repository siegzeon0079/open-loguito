# LOGO! Programming & View-Mapping Guide (`open-zba`)

Concise reference derived strictly from `src/open_zba/`
(`parser_lsc.py`, `parser_lma.py`, `fbd_to_lad.py`, `fbd_to_st.py`,
`render_il.py`, `render_sfc.py`, `render_svg.py`).

---

## 1. Block Opcodes (`parser_lsc.py`, `parser_lma.py`)

### 1.1 JavaSer `.lsc` / `.lld` Class → Canonical Opcode

| Category | Canonical Opcodes | Source Java Classes |
| --- | --- | --- |
| Logic gates | `AND`, `OR`, `XOR`, `NOT`, `NAND`, `NOR` | `AndBlock`, `OrBlock`, `XorBlock`, `NotBlock`, `NandBlock`, `NorBlock` |
| Edge gates | `AND_EDGE`, `NAND_EDGE` | `AndEdgeBlock`, `PecAndBlock`, `NandEdgeBlock`, `PecNandBlock` |
| Latches & relays | `RS`, `PULSE`, `STAIR` | `LatchingRelayBlock`, `RsBlock`, `PulseRelayBlock`, `StairsSwitchBlock` |
| Timers | `TON`, `TOF`, `TON/TOF`, `TONR`, `TP`, `WIPE`, `APULSE`, `SPULSE` | `OnDelayBlock`, `OffDelayBlock`, `OnOffDelayBlock`, `RetentiveOnDelayBlock`, `WipingRelayBlock`, `EdgeTriggeredWipingRelayBlock`, `WipingRelayPECBlock`, `AsyncPulseGeneratorBlock`, `SymmetricalPulseGeneratorBlock` |
| Counters & clocks | `CTUD`, `HOURS`, `FREQ`, `WTIM`, `YTIM`, `ASTRO`, `CLOCK`, `STOPW` | `CounterBlock`, `UpDownCounterBlock`, `HoursCounterBlock`, `ThresholdTriggerBlock`, `TriggerBlock`, `WeeklyTimerBlock`, `YearlyTimerBlock`, `AstronomicalClockBlock`, `ClockBlock`, `StopWatchBlock` |
| Analog & PID | `AMUX`, `ACMP`, `AMPLIFIER`, `ARAMP`, `ATHR`, `AWDG`, `AFILT`, `AMATH`, `MAX/MIN`, `AVG`, `PI`, `PWM`, `F2I`, `I2F` | `AnalogMuxBlock`, `AnalogComparatorBlock`, `AmplifierBlock`, `AnalogAmplifierBlock`, `AnalogRampBlock`, `RampControlBlock`, `AnalogTriggerBlock`, `AnalogThresholdTriggerBlock`, `AnalogWatchdogBlock`, `AnalogFilterBlock`, `AnalogMathBlock`, `AnalogMathsBlock`, `ArithmetikBlock`, `MaxMinBlock`, `AverageValueBlock`, `PiControllerBlock`, `PIControllerBlock`, `PIDBlock`, `PwmBlock`, `FloatToIntegerBlock`, `IntegerToFloatBlock` |
| I/O & network | `I`, `Q`, `M`, `AI`, `AQ`, `AM`, `NI`, `NQ`, `NAI`, `NAQ`, `HI`, `LO`, `X` | `InputBlock`, `OutputBlock`, `MarkerBlock`, `AnalogInputBlock`, `AnalogOutputBlock`, `AnalogMarkerBlock`, `NetworkInputBlock`, `NetworkNodeBlock`, `NetworkOutputBlock`, `SOutputBlock`, `NetworkAnalogInputBlock`, `AnalogNetworkNodeBlock`, `NetworkAnalogOutputBlock`, `HighBlock`, `LowBlock`, `VirtualOutputBlock` |
| HMI & misc | `MSG`, `KEY`, `TD_KEY`, `CKEY`, `SHREG`, `RAND`, `DLOG`, `UDF`, `DEPUTY` | `MessageBlock`, `MessageTextBlock`, `SoftkeyBlock`, `KeyInputBlock`, `TDFunctionKeyBlock`, `CursorKeyBlock`, `ShiftRegisterBlock`, `ShiftRegister8Block`, `ShiftRegisterInputBlock`, `RandomBlock`, `DataLogBlock`, `UdfBlock`, `UDFBlock`, `DeputyBlock` |
| Native KOP (`.lld`) | `POWER_RAIL`, `CONTACT`, `NC_CONTACT`, `COIL`, `ANALOG_COIL`, `ANALOG_CONTACT` | `LeftPowerRailBlock`, `ContactBlock`, `NegativContactBlock`, `CoilBlock`, `AnalogCoilBlock`, `AnalogContactBlock` |

Truncated 12-character fallback aliases (`_TRUNC_ALIAS`) normalize
`ANALOGTRIGGE → ATHR`, `WIPINGRELAYP → WIPE`, `TDFUNCTIONKE → TD_KEY`,
`KEYINPUT → KEY`, `SHIFTREGISTE → SHREG`, `ANALOGMATHS → AMATH`,
`ASYMPULSEGEN → APULSE`, `PECAND → AND_EDGE`, `PECNAND → NAND_EDGE`,
`ANALOGCOIL → ANALOG_COIL`, `ANALOGCONTAC → ANALOG_CONTACT`.

### 1.2 Numeric `.lma` UDF Opcodes (`_LMA_OPCODE_MAP`)

| Numeric Code | Opcode | ID Prefix |
| --- | --- | --- |
| `1` / `2` / `3` / `4` / `5` / `6` | `AND` / `NAND` / `OR` / `NOR` / `XOR` / `NOT` | `B###` |
| `33` / `34` / `35` / `36` | `TON` / `TOF` / `TON/TOF` / `TONR` | `B###` |
| `37` / `38` | `RS` / `PULSE` | `B###` |
| `43` / `44` | `CTUD` / `FREQ` | `B###` |
| `16777216` / `16777280` | `UDF_IN` / `UDF_OUT` | `IN#` / `OUT#` |
| `16777344` / `16777664` | `M` / `X` | `M#` / `X#` |

Unmapped numeric codes fall back to `OP<code>` (`B###`).

---

## 2. Parameter Formats (`parser_lsc.py`)

`_find_block_param()` checks `fParameter`, `fClockParameter`, and then
`fInConnectors[i].fParameter`. `_unwrap_int_or_ref()` resolves
`IntegerOrBlockReference`, `AnalogOrBlockReference`, `fIntValueProperties`,
`fProperties`, and `currentValue` into scalar values or block-ID references
(rejecting any `JSerObject(` string).

| Parameter Class | Extracted Keys |
| --- | --- |
| `ClockParameter` | `cam1`, `cam2`, … (e.g. `Mo-Fr 08:00-17:00`) from `fCam` (`fOnTime`/`fOffTime` ms mod 24h, `fAvailableModes`/`_CAM_DEFAULT_MODES`) |
| `CounterParameter` | `on`, `off`, `start` |
| `OnDelayParameter`, `OffDelayParameter`, `RetentiveOnDelayParameter` | `time` (formatted via `format_timer_preset()`) |
| `WipingRelayParameter` / `WipingRelayPECParameter` | `time` (plus `break_time`, `cycles` for PEC) |
| `AsymPulseGeneratorParameter`, `RandomParameter` | `h_time`, `l_time` |
| `AmplifierParameter` | `gain` (`fGain / 100`), `offset`, `sensor` |
| `PIDParameter` | `sp`, `kc`, `ti`, plus measurement `gain`/`offset`/`sensor` |
| `AnalogTriggerParameter`, `AnalogComparatorParameter` | `on`, `off`, plus measurement fields |
| `AnalogMuxParameter` | `v1`..`v4` |
| `AnalogMathsParameter` | `v1`..`v4`, `formula` using `_MATH_OP_MAP = {0: "+", 1: "-", 2: "*", 3: "/"}` |
| `MessageParameter` | `msg`, `prio`, `ack` |
| `PulseRelayParameter` | `pref` |

---

## 3. View Mapping Across `open-zba`

| View | Module | Behavior |
| --- | --- | --- |
| **FBD** | `render_svg.py` | Renders native FBD / `.lma` UDF diagrams with adaptive box widths, de-overlap relaxation, cut-connector stubs, and click-to-jump `↗` links on embedded `UDF` blocks. Sheets with `>= 40` blocks also offer compact split **Networks** cards. |
| **LAD** | `fbd_to_lad.py` + `render_svg.py` | Lowers FBD graphs and native `.lld` KOP diagrams into IEC 61131-3 LAD networks (`LadNetwork`), preserving primary FB pin names (`IN`, `S`, `CU`, `CLK`, `EN`). `AND_EDGE`/`NAND_EDGE` lower to `R_TRIG`/`F_TRIG`. |
| **ST** | `fbd_to_st.py` | Emits deterministic IEC 61131-3 `PROGRAM` / `FUNCTION_BLOCK` Structured Text with typed `VAR_INPUT`/`VAR_OUTPUT`/`VAR` blocks and normalized `TIME` literals (colon presets like `00:05` → `T#5s`). Available as a viewer tab, Copy ST button, and `.st` export. |
| **IL** | `render_il.py` | Emits IEC 61131-3 Instruction List (`LD`, `LDN`, `AND`, `ANDN`, `OR`, `ORN`, `XOR`, `XORN`, `ST`, `S`, `R`, `CAL`, `(* ... *)`) in topological order. Available as a viewer tab, Copy IL button, and `.il` export. |
| **SFC (Inferred)** | `render_sfc.py` | Conditionally rendered **only** when a diagram contains `>= 2` sequential stages with identifiable incoming transitions: `RS`/`SR` latches (`>= 2`), `SHREG`/`SHIFT_REG`, or a directed chain of `TON`/`TOF`/`TONR`/`TON_TOF` timers (`>= 2` stages, capped at 12). Supports live bilingual `EN`/`ES` switching via `data-en`/`data-es` attributes and dynamic `step_w = max(168, max_chars * 9 + 36)` (rounded even) so step labels fit inside the inner border. |
