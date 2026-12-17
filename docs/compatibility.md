# Formats and compatibility

The formats are written from public documentation: [Rockwell Import/Export](https://www.rockwellautomation.com/en-ie/docs/studio-5000-logix-designer/38-00/contents-ditamap/studio-5000-logix-designer/import-and-export.html), [Rockwell CSV record format](https://www.rockwellautomation.com/en-id/docs/studio-5000-logix-designer/38-00/contents-ditamap/studio-5000-logix-designer/import-and-export/csv-record-format.html), [PLCopen TC6 XML v2.01](https://www.plcopen.org/system/files/downloads/tc6_xml_v201_technical_doc.pdf) and [PLCopen import in Machine Expert](https://product-help.schneider-electric.com/Machine%20Expert/V2.2/en/SoMMenu/SoMMenu/D-SE-0083973.html).

**No generated file has been imported into the real vendor software yet** (Studio 5000, TIA Portal and Machine Expert were not available for automated tests). Please import into a test project first.

## To confirm on your machine

- **L5X:** program-level structure (`Program / Tags / Routines`), add-on instruction definitions and FBD sheets (`IRef`, `ORef`, `Block`, `Wire`). Block pin names for FBD (for example `TONR`, `TimerEnable`) come from documentation and memory. The import may require a `SoftwareRevision` lower than or equal to your Studio 5000 version; set it per program (target version) or at export time. Third-party sources say a file exported from a newer version typically does not import into an older one; this is not confirmed by Rockwell documentation we could read.
- **Rockwell tag CSV:** the exact header lines vary by version.
- **SCL (TIA Portal):** import as an external source, then *Generate blocks from source*. Behaviour may differ between TIA Portal versions and between S7-1200 and S7-1500.
- **PLCopen XML (Machine Expert):** import support depends on the version. Machine Expert V2.2 uses a new project format for POUs, but we found no statement about PLCopen XML compatibility between V2.0, V2.1 and V2.2.

If an import fails, open an issue with the software version, the exact error message and a small reference export from your software.

## Known limits

- Ladder is exported natively for **Rockwell only**. For Siemens and Schneider it is converted to structured text, with warnings for instructions that cannot be converted (for example `ONS`).
- Native FBD exists for Rockwell (AND, OR, XOR, NOT, ADD, SUB, MUL, DIV, comparisons, TON, TOF, CTU, CTD, edge triggers, and your AOIs) and for PLCopen. Unsupported blocks stop the Rockwell export with a clear message.
- The L5X import does not read FBD routines yet.
- All tags have program scope. `TIMER` and `COUNTER` tags are declared without member values except the preset.
- The static analysis is heuristic (it reads the neutral text, it is not a compiler). A tag "never written" can be normal for a physical input or a value written by an HMI.
- Quote analysis reads PDFs that contain text. Scanned PDFs need OCR, which is not supported.

## Ladder simulator

The simulator (Logic tab → **Simulate**) runs a simplified scan model of the neutral ladder text: rungs top to bottom, branches as OR, contacts, compares, coils (`OTE/OTL/OTU`), `ONS/OSR/OSF`, timers (`TON/TOF/RTO`), counters (`CTU/CTD`), `MOV/ADD/SUB/MUL/DIV/MOD/NEG/ABS/SQR/CPT`, `JSR/RET` and ladder AOIs called from a rung. It is **not** a controller emulator.

- Ladder, structured text (ST/SCL) and FBD are simulated (FBD networks are converted to structured text with the same converter used for Siemens/Schneider export, then run in text order). User AOIs / function blocks are simulated whichever language calls them (ladder, FBD or ST, with named `:=` / `=>` arguments) and whichever language their body uses; each instance keeps its own state, nested calls and `JSR` inside an AOI work. `EnableIn/EnableOut`, prescan logic and AOI `Pre/Post-scan` routines are not simulated. ST covers assignments, `IF/ELSIF/CASE/FOR/WHILE/REPEAT`, common functions and the `TON/TOF/TP/CTU/CTD/R_TRIG/F_TRIG/RS/SR` blocks; anything else (user function blocks, pointers, structures) is reported and not executed. Unknown instructions are treated as a pass-through (a warning says so).
- Time advances by a fixed step per scan (10 ms to 1 s); there is no task scheduling, prescan, fault handling or real I/O.
- `CTD` semantics are approximate. Timer/counter behaviour follows the usual description of Logix instructions, not a test against a real controller.
- Use it to check the logic you wrote; do not rely on it to validate a machine's safety behaviour.
- Test scenarios (`set`, `wait`, `expect`, `force`, `unforce`, `reset`) run on the same model, so they share these limits. A passing scenario shows the logic matches what you wrote, not that the machine behaves safely.

## Format references

A reference is the analysis of a real file you export from your software version. What it changes: for L5X exports, `SchemaRevision`, `SoftwareRevision` and `ExportOptions` are taken from it; the comparison lists attributes and elements that differ from the reference; the AI receives a short summary. What it does **not** do: it does not rewrite the exporter's structure for each version, and the comparison only knows what your (usually small) reference file contains, so an "absent from reference" item is informational. The reference-matching code was tested with a hand-written sample file, not with real exports from every software version.

## Updates

The check (GitHub releases API) and the SHA-256 verification are covered by automated tests with mocked network calls. The replacement step is a generated Windows batch script (wait for exit, move the new exe over the old one, roll back on failure, relaunch); it was **not** run on a real Windows machine from the development environment. The exe is not code-signed, so SmartScreen may still warn. If an in-place update fails, download the exe from the releases page; the previous one is kept as `AutoLogik.exe.bak`.

## Windows packaging

The release workflow builds the exe, the portable zip and the Inno Setup installer on a real Windows runner, starts the exe and checks `/health` (and that portable mode writes its `data` folder), then runs a silent install and uninstall of the installer. The look (menu bar, command bar, status bar, Windows 11 colours and radii) was checked in Chromium on Linux with a fallback font: Segoe UI is only used on Windows, and the window title bar and its buttons are the native Windows ones (WebView2/pywebview), not drawn by the app. Link opening and the window-title bridge go through pywebview and were not run on Windows from the development environment.
