# CADe_SIMU Format (Clean-Room Specification)

This document describes the CADe_SIMU schematic/PLC stream format as reverse-engineered
clean-room from cleartext corpus structures (22 files, 4,183 records, 30 unique
type codes, 100% exact parse). It is an independent description for read-only
inspection and is not derived from vendor documentation.

The 30-code table in Section 6 is the **initial 22-schematic discovery snapshot**,
not the current application catalog. The current verified 135-entry
`TYPE_CATALOG` is documented in the
[CADe_SIMU programming guide](CADESIMU_PROGRAMMING_GUIDE.md).

## 1. Container & Encoding

| Property | Value |
| :--- | :--- |
| File extensions | `.cad` or none (magic sniffing required) |
| Wrapper archives | `.zip` (recursive, see Section 7) |
| Text encoding | `cp1252` (Windows-1252) |
| Line structure | Single line, no line terminators |
| Magic header | `CADe_SIMU` |

Overall stream layout:

```
CADe_SIMU*<records>$$$<sheet_meta>&&&<titleblock>
```

- `<records>`: `*`-separated record token runs (Sections 2-4).
- `$$$`: separator between the record body and the sheet trailer.
- `<sheet_meta>`: `*`-separated sheet tokens; the meta section ends with `*<W>*<H>` (e.g. `279*210`, `400*400`) in drawing units.
- `&&&`: separator between sheet meta and the title block.
- `<titleblock>`: `*`-delimited fields — 6 padded header/author slots `[0..5]`, `[6]`=date (e.g. `09-Nov-2017`), `[7]`=sheet, `[8]`=total_sheets, `[9]`=title, then 14 visibility/grid flags — all before the `***$$$&&&` terminator.

**Overwrite-without-truncation quirk:** two real corpus files contain stale
record bytes from an older, longer save *after* the first `***$$$&&&`
terminator. Always split on the FIRST `$$$` / `&&&` (never `rsplit`) and
truncate the title block at the first `$$$`.

## 2. Record Tokenizer (Variable Length)

The record body is split on `*`. Each record is a token run identified by:

1. Start: token index `i` where `rec_id = tokens[i]` (an integer) and the next token `tokens[i+1]` contains `#` (the **type token**).
2. End: the next token `j >= i+2` that contains `#` — the final `<net2>#<tail_extra>` token.
3. The next record starts at `j + 1`.

### Type token

```
<type_code>#<label>#<...pin/parameter parts...>
```

Examples:

| Type token | Meaning |
| :--- | :--- |
| `10050#I1#########` | NO ladder contact labeled `I1` |
| `8000#s1##13#14######` | Pushbutton `s1` with pin labels `13`/`14` |
| `10066#T1##IN#Q#0#3####` | TON timer `T1`, pins `IN`/`Q`, time base `0`, preset `3` |
| `10202#LOGO#########` | Siemens LOGO! module `LOGO` |
| `10500#A##50#50#-a0##-a1#-a0##-a1#EV1` | Single-acting cylinder `A` (see Section 5) |

## 3. Wire & Junction Classification (4000-4019)

| type_code | Corpus count | Role | Geometry |
| :--- | :--- | :--- | :--- |
| `4000` | 12 | AC phase (L) wire | Segment `(x, y) -> (x2, y2)` |
| `4001` | 787 | Junction dot (connection node) | Point (`x == x2`, `y == y2` on 787/787 records) |
| `4009` | 118 | AC neutral (N) / blue wire | Segment `(x, y) -> (x2, y2)` |
| `4018` | 1,788 | DC positive (+) / signal / ladder wire | Segment `(x, y) -> (x2, y2)` |
| `4019` | 453 | DC negative (-) wire | Segment `(x, y) -> (x2, y2)` |

## 4. Component Records

### Standard record (25 tokens)

| Token index | Field |
| :--- | :--- |
| `[0]` | `rec_id` |
| `[1]` | type token |
| `[2..9]` | 8 flag fields |
| `[10..13]` | `x, y, x2, y2` (anchor + secondary point, drawing units) |
| `[14..17]` | `bx, by, w, h` (bounding box, relative to the anchor) |
| `[18..22]` | 5 auxiliary fields |
| `[23]` | `net1` (file-declared net id) |
| `[24]` | `net2#<tail_extra>` |

### Relative bounding boxes (`bx`, `by`)

For every non-wire component, `[14..15]` (`[15..16]` on 26-token cylinders) are
**relative offsets** from `(x, y)` on a 3-unit grid, not absolute sheet
coordinates. The absolute box is `(x + bx, y + by, w, h)`, e.g.:

- `10500` single-acting cylinder: `bx=-21, by=-9, w=69, h=57`
- `10501` double-acting cylinder: `bx=-18, by=-9, w=69, h=57`
- `10202` LOGO!: `bx=-3, by=-3, w=87, h=105`
- `10203` S7-1200: `bx=-3, by=-3, w=165, h=141`

### Non-wire `(x2, y2)` residue

Non-wire components normally have `x2=0, y2=0`, but copied/moved parts
occasionally retain non-zero drag offsets (e.g. `-279, -93`). `(x2, y2)` is
always ignored for components; geometry comes from `(x, y)` plus
`(bx, by, w, h)` only.

### Exact pin offsets `(dx, dy)` from `(x, y)`

Verified by intersecting all 2,371 wire segments against component coordinates:

| Family (codes) | Pins `(dx, dy)` |
| :--- | :--- |
| 1-pin power rails `3000`/`3001`/`3008`/`3009` (`bx=-12, by=-9, h=3, w=6`) | `(0, 0)` |
| 2-pin power rails `3003` (dual AC L/N), `3010` (dual DC +/-), `w=12` | `(0, 0)` = L/+ and `(6, 0)` = N/- |
| Field inputs `8000`/`8004`/`8008`/`8012` (bbox `-18,-3,6,15`) | `(0, 0)` = 13, `(0, 12)` = 14 |
| Field outputs `9003` (A1/A2), `9008` (X1/X2) (bbox `-15,-3,9,15`) | `(0, 0)` = A1/X1, `(0, 12)` = A2/X2 |
| AC Motor `1002` (bbox `-12,-6,24,24`) | `(0, 0)` = U1, `(12, 0)` = V1 |
| Ladder contacts & coils `10050`/`10051`/`10060`/`10061`/`10062` (bbox `-3,-9,15,9`) | `(0, 0)` = left, `(12, 0)` = right |
| FBD gates `10000`/`10010` (bbox `-3,-9,21,15`) | `(0, 0)` = IN1, `(0, 6)` = IN2, `(15, 6)` = OUT |
| Ladder TON `10066` (bbox `-3,-9,21,15`) | `(0, 0)` = IN, `(15, 6)` = Q |
| PLC modules `10202`/`10203` | exact terminal maps (Section 4b) |
| Pneumatic cylinders `10500`/`10501` | **no wire pins** — they bind to solenoids by tag subfields (Section 5) |

### 4b. Exact PLC Terminal Maps

Cross-verified against wired switches/solenoids and Ladder I/Q tags.

**Siemens LOGO! (`10202`, bbox `-3,-3,87,105`):**

- Top (`dy=0`): `P1=(12,0)`, `P2=(18,0)`, `I1=(24,0)`, `I2=(30,0)`, `I3=(36,0)`, `I4=(42,0)`, 6-unit terminal divider gap at `dx=48`, `I5=(54,0)`, `I6=(60,0)`, `I7=(66,0)`, `I8=(72,0)`.
- Bottom (`dy=102`, dry-contact relay pairs): `Q1=(12,102)/(18,102)`, `Q2=(30,102)/(36,102)`, `Q3=(48,102)/(54,102)`, `Q4=(66,102)/(72,102)`.

**Siemens S7-1200 (`10203`, bbox `-3,-3,165,141`):**

- Top (`dy=0`): `L1=(9,0)`, `N=(15,0)`, `PE=(21,0)`, `L+=(27,0)`, `M=(33,0)`, `1M=(39,0)`, then the DI bank stepping by `+6`: `I0.0=(45,0)`, `I0.1=(51,0)`, `I0.2=(57,0)`, `I0.3=(63,0)`, ...
- Bottom (`dy=138`): `1L=(81,138)`, then the DQ bank stepping by `+6`: `Q0.0=(87,138)`, `Q0.1=(93,138)`, `Q0.2=(99,138)`, ...

## 5. Pneumatic Cylinder Records (26 tokens — `10500` / `10501`)

Cylinder records carry **9 flags in `[2..10]`**, shifting all subsequent fields by one:

| Token index | Field |
| :--- | :--- |
| `[0]` | `rec_id` |
| `[1]` | type token (see subfields below) |
| `[2..10]` | 9 flag fields |
| `[11..14]` | `x, y, x2, y2` (`x2, y2` ignored — drag residue) |
| `[15..18]` | `bx, by, w, h` |
| `[19..23]` | 5 auxiliary fields |
| `[24]` | `net1` |
| `[25]` | `net2#<tail_extra>` |

Type-token subfields for `10501#-A##50#50#-a0##-a1#-a0##-a1#ev1` + `tail_extra=ev2`:

| Subfield | Meaning |
| :--- | :--- |
| `[1]` | cylinder tag (`-A`) |
| `[3]` | extend speed % (50 or 25) |
| `[4]` | retract speed % (50 or 25) |
| `[5]` | retracted limit switch tag (`-a0`) |
| `[7]` | extended limit switch tag (`-a1`) |
| `[11]` | extend solenoid (`ev1`) |
| `tail_extra` | retract solenoid (`ev2`/`ev4`/`ev5`/`ev8` for bistable 5/2 valves, or spring-return / stale residue for monostable `10500` and monostable `10501`) |
| `tokens[19]` | valve-mode code (`0` = `monostable_3_2`, `1` = `monostable_5_2`, `6` = `bistable_5_2`; monostable valves ignore `tail_extra` as an active retract solenoid) |

## 6. Initial 22-Schematic Discovery Snapshot (30 observed codes)

| Code | Family | Description |
| :--- | :--- | :--- |
| `1002` | motor | AC Motor (`U1`/`V1`) |
| `3000` | rail | `L` phase rail |
| `3001` | rail | `N` neutral rail |
| `3003` | rail | Dual AC L/N rail |
| `3008` | rail | `+24V` power rail |
| `3009` | rail | `0V` power rail |
| `3010` | rail | Dual DC +/- rail |
| `4000` | wire | AC phase (L) wire |
| `4001` | junction | Junction dot (connection node) |
| `4009` | wire | AC neutral (N) wire |
| `4018` | wire | DC positive / signal / ladder wire |
| `4019` | wire | DC negative wire |
| `8000` | input | Pushbutton NO |
| `8004` | input | Pushbutton NC |
| `8008` | input | Pushbutton switch |
| `8012` | input | Limit switch |
| `9003` | output | Solenoid valve coil |
| `9008` | output | Pilot lamp |
| `10000` | gate | AND gate (2-input) |
| `10010` | gate | OR gate (2-input) |
| `10050` | ladder | NO contact |
| `10051` | ladder | NC contact |
| `10060` | ladder | Output coil |
| `10061` | ladder | Set coil |
| `10062` | ladder | Reset coil |
| `10066` | ladder | TON timer (label, `IN`/`Q`, time base + preset) |
| `10202` | plc | Siemens LOGO! (IP in `tail_extra`) |
| `10203` | plc | Siemens S7-1200 (IP in `tail_extra`) |
| `10500` | pneumatic | Single-acting cylinder |
| `10501` | pneumatic | Double-acting cylinder |

Unmapped codes are preserved verbatim (geometry, label, and `net1`/`net2`
connections) and reported as `CIM001` lint findings.

## 7. Wrapper `.zip` Archives

- Nested zip traversal is bounded to `MAX_ZIP_DEPTH = 3` (outer zip = depth 1).
- All decompressed member sizes share one cumulative budget (`MAX_ZIP_TOTAL_BYTES`).
- Only members named `*.cad` or without an extension are candidates; each must
  still pass the `CADe_SIMU` magic check.

## 8. Netlist Semantics

- Wires record a file-declared net id in `[23]` (`net1`); the `[24]` `net2` value is
  used as a fallback.
- **`rec_id` (`tokens[0]`) is NOT unique** — copy-paste duplicates occur in 10/22
  corpus samples. All graph edges, pins, and cross-references are keyed by the
  sequential record index (`idx`, 1-based record ordinal).
- **Junction-on-segment guarantee:** every `4001` junction point lying on a wire
  segment (endpoint OR interior, including orthogonal `x1 == x2` / `y1 == y2`
  T-joints) is unioned with that wire so all T-connections resolve
  deterministically.
- **Pin-to-pin abutment:** component pins that coincide exactly with no
  connecting wire between them (57 shared points in the corpus) are connected —
  CADe_SIMU permits symbols placed so pins touch directly.
- **Un-simulated gate-to-coil wires can carry `net_id = 0`** — the authoritative
  netlist is rebuilt geometrically with union-find over wire endpoints, junction
  dots, coincident pins, and the exact component pin offsets of Section 4.
  Declared ids serve as a cross-check (`CIM003` merge / `CIM004` split /
  `CIM005` zero-id recovery findings).
- Nets are named after the rail pin they contain (`+24V`, `0V`, `L`, `N`, `+`,
  `-`); other nets are `N<declared_id>`.
- Pneumatic cylinders participate in the netlist only via their solenoid tag
  subfields (Section 5), never via wire geometry.

## 8b. Rung Logic Semantics (C1.3)

- Contacts (`10050` NO / `10051` NC) are directed `L -> R`; FBD gates
  (`10000` AND / `10010` OR) are `(IN1, IN2) -> OUT`; TON timers (`10066`) are
  `IN -> Q`; field inputs (`8000`/`8004`/`8008`/`8012`) are directed `13 -> 14`
  (pin 13 is always the +24V side, 117/117 corpus cases).
- Coils (`10060` `=`, `10061` `S`, `10062` `R`) are solved by backtracking
  strictly Right-to-Left from the coil left-pin net to the `+24V` (or dual-DC
  `+`) rail nets, with memoization and a cycle stack guard.
- Series contacts combine with `AND`, parallel branch drivers on one net with
  `OR`, NC contacts with `NOT`; equations are ordered top-to-bottom,
  left-to-right by coil `(y, x)`.
- PLC I/O cross-reference: input terminals trace to field inputs and
  Ladder/FBD contact usage; output terminals trace to field outputs
  (`9003`/`9008`/`1002`) and `=`/`S`/`R` coil drivers. Pneumatic links are
  device-centric: one link per distinct solenoid / limit-switch component
  matched (case-insensitively) against cylinder tag subfields.

## 9. Lint Finding Codes

Parse/netlist findings (`findings`):

| Code | Severity | Meaning |
| :--- | :--- | :--- |
| `CIM001` | warning | Unmapped type code (fallback preserved) |
| `CIM002` | warning | Truncated or malformed record |
| `CIM003` | info | Geometric net merges multiple declared net ids |
| `CIM004` | warning | Declared net id split across disconnected geometric nets |
| `CIM005` | info | `net_id = 0` wire recovered via geometry |
| `CIM006` | info/warning | Missing `$$$` trailer or invalid sheet size |
| `CIM008` | info | Duplicate record id (keyed by sequential idx) |

Rule-based lint findings (`lint_findings`, one function per rule in
`lint.py` — `LINT_RULES`):

| Rule | Severity | Meaning |
| :--- | :--- | :--- |
| `wired_input_unused_in_logic` | warning | Wired PLC input never referenced by a Ladder/FBD contact |
| `wired_output_undriven_in_logic` | warning | Wired PLC output not driven by any coil or gate |
| `logic_input_unwired_on_plc` | warning | Contact references an existing-but-unwired PLC input terminal |
| `logic_output_unwired_on_plc` | warning | Coil drives an existing-but-unwired PLC output terminal |
| `duplicate_normal_coil` | warning | Two or more normal `=` coils share a tag |
| `case_mismatch_tags` | warning | The same tag appears with different letter cases |
| `solenoid_shared_across_cylinders` | info | One solenoid valve drives two or more cylinders |
