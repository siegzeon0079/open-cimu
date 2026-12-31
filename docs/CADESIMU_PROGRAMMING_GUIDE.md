# CADe_SIMU Programming Guide

Agent-facing reference for the supported CADe_SIMU file, topology, rung, and
pneumatic-analysis subset in this repository. This is a clean-room description
of local parser behavior, not a vendor programming manual.

## Safety and Scope

`open-cimu` is a read-only offline inspector. It parses files and derives
geometry, Boolean expressions, cross-references, and bounded pneumatic
sequence summaries; it does not execute PLC code or model a real-time PLC scan.
Never use these derived results as commissioning evidence or as a substitute
for review in the vendor IDE and hardware-in-the-loop tests.

The optional interactive C3.3 simulator is **HELD** pending completion of
open-loguito simulator Wave 1. Do not describe the current static analysis as a
runtime simulator.

## Stream and Record Grammar

Input streams are single-line Windows-1252 (`cp1252`) bytes, usually named
`.cad` but also accepted without an extension when the `CADe_SIMU` magic header
matches. The logical layout is:

```text
CADe_SIMU*<records>$$$<sheet_meta>&&&<titleblock>
```

Records are `*`-separated. A record begins at `tokens[i]` (`rec_id`) when
`tokens[i+1]` is a `#`-containing type token. It ends at the next token
`j >= i+2` containing `#`, whose shape is `<net2>#<tail_extra>`. Record length
is therefore variable.

| Record kind | Token count | Flags | Geometry | Net tail |
|---|---:|---|---|---|
| Standard component or wire | 25 | `[2..9]` | `[10..13]` = `x,y,x2,y2`; `[14..17]` = `bx,by,w,h` | `[23]` = `net1`; `[24]` = `net2#tail` |
| Pneumatic cylinder `10500` / `10501` | 26 | `[2..10]` (9 flags) | `[11..14]` = `x,y,x2,y2`; `[15..18]` = `bx,by,w,h` | `[24]` = `net1`; `[25]` = `net2#tail` |

Two observed files contain stale bytes after the first `***$$$&&&` trailer
terminator. The parser partitions on the first `$$$` and truncates title-block
fields at the next `$$$`; do not use `rsplit` or treat trailing bytes as new
records.

Malformed records shorter than 25 tokens or without a `#` in the type token
are skipped with a `CIM002` warning. A missing or invalid trailer produces
`CIM006` and default sheet dimensions. Byte decoding uses
`data.decode("cp1252", errors="replace")`: invalid byte sequences can become
replacement characters in labels, but do not change the parser into an
execution path. Numeric fields that cannot be parsed use their local fallback;
do not infer that a displayed zero was explicitly encoded as zero.

### Resource Bounds

The constants in [`limits.py`](../src/open_cimu/limits.py) are the accepted
resource contract:

| Limit | Value |
|---|---:|
| One plain stream or ZIP member | 8 MiB |
| Parsed records per stream | 20,000 |
| Nested ZIP depth (outer archive is depth 1) | 3 |
| Cumulative decompressed bytes for one ZIP traversal | 64 MiB |

The format is a single line, so byte and record limits are used instead of a
separate line-count limit.

## Verified Type Catalog

[`parser_cad.TYPE_CATALOG`](../src/open_cimu/parser_cad.py) currently contains
135 entries. Families and exact code membership:

| Catalog group | Entries |
|---|---|
| Power equipment (8) | `1051`, `1052`, `1053`, `1054`, `1055`, `1057`, `1058`, `1061` |
| Protection (16) | `5000`, `5001`, `5002`, `5003`, `5008`, `6000`, `6001`, `6002`, `6003`, `6006`, `6007`, `6008`, `6009`, `6010`, `6011`, `6017` |
| Contacts, contactors, coils, and ladder blocks (31) | Contacts: `7000`, `7001`, `7004`-`7009`; contactors: `2000`, `2001`, `2006`, `2008`, `7018`; outputs: `9000`, `9003`-`9005`, `9008`, `9009`, `9013`, `9041`; ladder: `10050`, `10051`, `10060`-`10063`, `10066`-`10069` |
| Motors (7) | `1000`, `1001`, `1002`, `1003`, `1004`, `1006`, `1007` |
| PLC I/O and field devices (30) | PLC modules/terminal strips: `10202`-`10206`; field inputs: `8000`, `8001`, `8004`, `8005`, `8008`, `8009`, `8011`-`8014`, `8016`-`8018`, `8023`, `8100`; sensors: `7500`, `7501`, `7506`, `7512`, `7513`, `7520`, `7526`, `7532`, `7551`, `7559` |
| Pneumatic cylinders (2) | `10500`, `10501` |
| Automation and graphics (16) | Gates: `10000`, `10010`; GRAFCET: `10100`-`10103`, `10106`, `10108`; graphics: `1`-`6`; annotations: `8`, `20000` |
| Wiring, rails, junctions, and terminals (25) | Rails: `3000`-`3005`, `3007`-`3014`; wires: `4000`, `4009`, `4010`, `4018`, `4019`; junction: `4001`; terminals: `4002`-`4004`, `4011`, `4012` |

Unmapped codes are retained as fallback components with their geometry, label,
and net metadata and receive a `CIM001` warning. A catalog entry does not imply
that every code has a verified electrical pin map or is supported by the rung
solver.

## Pin and Geometry Conventions

Electrical pin maps are maintained in
[`netlist.PIN_OFFSETS`](../src/open_cimu/netlist.py) and
`netlist.PLC_PIN_MAPS`. Offsets are `(dx, dy)` from the component anchor
`(x, y)`, not from the sheet origin. `CadComponent.box()` computes the absolute
glyph box as `(x+bx, y+by, x+bx+w, y+by+h)`.

| Family / codes | Verified pin convention |
|---|---|
| Single rails `3000`, `3001`, `3008`, `3009` | One pin at `(0,0)`: `L`, `N`, `+24V`, or `0V` respectively |
| Dual rails `3003`, `3010` | `(0,0)` and `(6,0)`: `L/N` or `+/-` |
| Supply bars `3004`, `3005`, `3007`, `3011` | Named supply taps at 6-unit intervals; tall variants use vertical offsets, with direction selected from the bounding box |
| Standard field inputs | `13=(0,0)`, `14=(0,12)` for `8000`, `8001`, `8004`, `8005`, `8008`, `8009`, `8012`, `8013`, `8016`, and `8017` |
| Changeover inputs | `8011`: `11=(3,0)`, `12=(0,12)`, `14=(6,12)`; `8014`: `11=(0,0)`, `13=(9,0)`, `12=(0,12)`, `14=(9,12)`; `8018`: `95/96` at `(0/9,0)`, `97/98` at `(0/9,12)` |
| Auxiliary/timer contacts | `7000`: `13/14`; `7001`: `11/12`; `7004`: `67/68`; `7005`: `55/56`; `7008`: `27/28`; `7009`: `15/16`, all top/bottom at `(0,0)` / `(0,12)`; `7006` is `15/17` top and `16/18` bottom at x `0/9` |
| Two-/three-pole main contacts | Two-pole pairs `1/3` top, `2/4` bottom at x `0/6`; three-pole pairs `1/3/5` top, `2/4/6` bottom at x `0/6/12` |
| Ladder `10050`/`10051`/`10060`-`10062` | `L=(0,0)`, `R=(12,0)` |
| FBD gates `10000`/`10010` | `IN1=(0,0)`, `IN2=(0,6)`, `OUT=(15,6)` |
| TON `10066` | `IN=(0,0)`, `Q=(15,6)` |
| Counter `10063` | `R/C/D=(-6,0/-6,6/-6,12)`, `Q=(15,12)`; cataloged but not solved |
| Output coils `9000`, `9003`-`9005` | `A1=(0,0)`, `A2=(0,12)`; lamps use `X1/X2` |
| Motors | `1002`: `U1=(0,0)`, `V1=(12,0)`; `1000`: `U1/V1/W1/PE` at x `0/6/12/18`, y `0`; `1001` adds `W2/U2/V2` at x `0/6/12`, y `24` |
| Sensors | Two-wire types use `1/2`; three-wire `7501`/`7513` use `+`, `-`, and `S` |
| PLC `10202` LOGO! | At y `0`: `P1/P2` x `12/18`, `I1`-`I4` x `24/30/36/42`, gap at x `48`, `I5`-`I8` x `54/60/66/72`; at y `102`, `Q1`-`Q4` pairs x `12/18`, `30/36`, `48/54`, `66/72` |
| PLC `10203` S7-1200 | At y `0`: `L1/N/PE/L+/M/1M` x `9/15/21/27/33/39`, then DI from x `45` every 6; at y `138`: `1L` x `81`, then DQ from x `87` every 6 |
| PLC terminal strips `10204`/`10205` | One pin named `1` at `(0,0)` / `(0,24)` respectively |
| Cylinders `10500`/`10501` | No electrical wire pins. Link through parsed tag subfields instead |

Use the source map for exact code-specific exceptions (including rotated
symbols and multi-pole devices). Unmapped codes expose only an anchor fallback;
never invent terminal locations from a glyph box.

## Supported Static Rung Subset

[`logic_solver.py`](../src/open_cimu/logic_solver.py) walks upstream from the
left pin of each output coil to `+24V` or the dual-DC `+` rail:

- Ladder NO/NC contacts: `10050` and `10051`.
- Field inputs: `8000`, `8004`, `8008`, and `8012` (pin direction `13 -> 14`).
- Two-input FBD AND/OR: `10000` and `10010`.
- Ladder TON: `10066` (`IN -> Q`).
- Output coils: `10060` (`=`), `10061` (`S`), and `10062` (`R`).

Series drivers combine with `AND`; parallel drivers on one net combine with
`OR`; NC contacts add `NOT`. Traversal is right-to-left, memoized, and cycle
guarded. Equations are sorted by coil `(y, x, idx)`. `10067`-`10069` timer
blocks and `10063` counters are cataloged/renderable but are not registered
solver drivers. `TOF`, counters, `NOT`, and `XOR` are extension points, not
implemented behavior.

This is static equation extraction, not execution of project code, timer
simulation, or a full IEC runtime. The generated ST/Boolean text describes the
supported graph subset and can contain unsolved rungs. C3.3 interactive
simulation remains **HELD**.

## Pneumatic Cross-Reference and Sequence Analysis

Cylinder records `10500`/`10501` carry cylinder, solenoid, and limit-switch tag
subfields. The parser reads the valve mode from raw `tokens[19]`, normalizing
it to `params["valve_type"]`:

| `tokens[19]` | Meaning | Retract output behavior |
|---|---|---|
| `0` | Monostable 3/2 | No active retract solenoid |
| `1` | Monostable 5/2 | No active retract solenoid |
| `6` | Bistable 5/2 | Retract solenoid is active |

In the current source, this is `tokens[19]`; the nine cylinder flags are
`tokens[2:11]`. Do not treat an arbitrary flag as the valve-mode field.

[`plc_xref.py`](../src/open_cimu/plc_xref.py) matches cylinder subfield tags
case-insensitively to solenoid and limit-switch labels, then associates those
devices with mapped PLC output/input terminals using net and equation indexes.
Cylinders are linked by tags, not by their drawing geometry.

[`pneumatic_seq.py`](../src/open_cimu/pneumatic_seq.py) derives motion steps
from solved Boolean equations, mapped PLC I/O, valve modes, and limit-switch
states. It uses a small recursive-descent Boolean evaluator, a 16-macro-step
cap, and at most 16 micro-scan iterations per settle loop; it detects repeated
states as cycles. This is a bounded analysis summary, not physical simulation
or a controller scan model.

## Agent Pitfalls / Do Not Assume

- Do not decode as UTF-8: bytes are CP1252, and invalid bytes are replaced.
- Do not treat `rec_id` as unique. Use sequential `idx` for graph references.
- Do not use declared `net1`/`net2` IDs as the topology authority; geometric
  union-find is authoritative.
- Do not treat `bx/by` as absolute coordinates. They are offsets from `x/y`;
  non-wire `x2/y2` is usually stale drag residue, except code `4002`.
- Do not require a `.cad` suffix. Extensionless files still require the
  `CADe_SIMU` magic header.
- A ZIP can hold multiple eligible streams/sheets. Member order is
  deterministic; analysis prefixes named nets by sheet before analysis.
- A catalogued type can still be unsupported by the rung solver or lack an
  exact pin map. Preserve unknowns and warnings instead of guessing.
- Never describe static equations or pneumatic sequence summaries as deployed
  PLC behavior, safety validation, or commissioning approval.
