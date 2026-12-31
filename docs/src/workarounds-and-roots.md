# Track workarounds and components

Temporary upstream fixes and forgotten external entry points quietly accumulate debt. Kintsugi tracks dated workarounds and names host components no need explains, and Kiwari names code nothing calls.

```mermaid
flowchart TB
  you(["You"]) -->|"pin, patch or force beside the code"| fix["Workaround beside the code"]
  fix -->|"declares a kintsugi.workarounds entry"| entry["Kintsugi workaround entry"]
  entry -->|"evaluated on every build"| build["Every build"]
  build -->|"past date or obsolete"| warning["Build warning"]
  entry -->|"optional nightly probe run by"| nightly["Kintsugi's nightly check"]
  nightly -->|"gives due, unneeded or unclear-test entries to"| agent["Repair agent"]
  agent -->|"asks when it cannot tell"| you
  warning -->|"prints files and removal steps"| you
  you -->|"declares why an entry point exists"| need["Need entry"]
  kintsugi["Kintsugi"] -->|"defines kintsugi.needs entries"| need
  need -->|"covers components at declared locations"| coverage["kin coverage"]
  coverage -->|"lists uncovered components and lost needs"| you
  coverage -->|"reports added components and lost needs"| review["Pipeline review"]
  review -->|"raises each component for your answer"| you
  need -->|"names servedBy code to subtract"| unused["kiwari unused"]
  unused -->|"lists code nothing in the project calls"| you
  g1["GAP: added code reaches review for hosts, not code"]:::gap
  unused -.- g1 -.- review
  classDef gap stroke:#d33,stroke-width:3px,color:#d33
```

| Part | How it's set up now | Lives in |
| --- | --- | --- |
| Workarounds | Kintsugi owns dated entries, so a build warns once the review date passes or the predicate turns true. Builds never run probes; `kin workarounds --test` does, and with `services.kintsugi.workarounds.enable` a nightly check runs it and gives an agent the due, unneeded or unclear entries. | [Workarounds in Kintsugi](https://github.com/Cody-W-Tucker/kintsugi) |
| Needs | Each entry states an experience someone outside the project relies on and the components or locations that serve it. Kintsugi owns the schema, declared as `kintsugi.needs`. | [Needs module](https://github.com/Cody-W-Tucker/kintsugi) |
| Coverage report | Reads evaluated NixOS hosts, including `systemd-nix` units, then lists uncovered components, a needs tree and newly added components. | [Coverage in Kintsugi](https://github.com/Cody-W-Tucker/kintsugi) |
| Unused code | Lists Python, Go and JavaScript code nothing in the project calls, minus the `servedBy` names needs declare. | [Unused tool](../../tools/unused/) |

## Dated workarounds in Kintsugi

Kiwari no longer declares workarounds, so expiry belongs to the tool that lists and tests them.

- **What goes in:** reason, upstream link, review date, what breaks, removal steps, optional predicate, probe and kept need, declared as `kintsugi.workarounds`.
- **What comes out:** quiet builds while needed, and warnings naming files and steps once due or obsolete; `kin workarounds` lists entries and its test mode runs their probes.
- **Who uses it:** a host project imports Kintsugi's NixOS and Home Manager modules, as the NixOS VPS template does; Kiwari keeps only the migration error and update note for old callers.
- **What it relies on:** `kintsugi.today`, the probe program, and `kin` in the dev shell for listing and testing probes.
- **What you can change:** every field, and delete the entry once upstream fixes the breakage; [the migration note](../../updates/2026-12-31-workarounds-to-kintsugi.md) covers projects leaving Kiwari's former module.

## Coverage and unused code

The dependency graph stops at its edge; a need records why the outside still reaches in.

- **What goes in:** an experience, component names or locations, optional parent, and Kintsugi's optional objectives and alerts.
- **What comes out:** uncovered host components, including `systemd-nix` units, lost needs, a needs tree, and added or lost components from the merge base. Code nothing in the project calls is listed separately, minus `servedBy` names. A host whose components and needs cannot be read is named with Nix's error and the option being read, though it may still build.
- **Who uses it:** NixOS VPS review asks the person about added components and lost needs; review never edits a need. You read the unused list to delete dead code or declare a need. `kin coverage` reads experience, `servedBy`, `at` and `partOf`; nothing in Kiwari acts on objectives or alerts.
- **What it relies on:** Git, flake evaluation for hosts, and `vulture`, `deadcode` or `knip` for code, each named when its dev shell lacks it.
- **What you can change:** declare beside the serving module, cover components by location, delete when unused.

## Gaps

| Gap | What it costs you | A way to close it |
| --- | --- | --- |
| Added code never reaches pipeline review. | `kin coverage --changed` compares NixOS hosts only, and only the NixOS VPS template tells review to run it; Python, Go or JavaScript code passes review unasked. | Add `kiwari unused` to the other templates' review instructions, so review raises unused code the way it raises added components. |
