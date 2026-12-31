# Track workarounds and components

Temporary upstream fixes and forgotten external entry points quietly accumulate debt. Kintsugi names host components no need explains, and Kiwari names code nothing calls.

```mermaid
flowchart TB
  you(["You"]) -->|"pin, patch or force beside the code"| fix["Workaround in NixOS,<br/>Home Manager or flake"]
  fix -->|"declares"| entry["Workaround entry<br/>reason, review date, undo, probe"]
  entry -->|"names the need it protects"| need["Need entry<br/>experience and servedBy or at"]
  entry -->|"evaluated on every build"| build["Every build and flake check"]
  build -->|"past date, obsolete or probe fails"| warning["Build warning or failing probe check"]
  warning -->|"prints files and removal steps"| you
  you -->|"declares why an entry point exists"| need
  kintsugi["Kintsugi<br/>needs schema"] -->|"defines kintsugi.needs entries"| need
  need -->|"covers components at declared locations"| coverage["kin coverage<br/>Kintsugi, NixOS hosts"]
  coverage -->|"lists uncovered components and lost needs"| you
  coverage -->|"reports added components and lost needs"| review["Pipeline review"]
  review -->|"raises each component for your answer"| you
  need -->|"names servedBy code to subtract"| unused["kiwari unused<br/>Python, Go and JavaScript"]
  unused -->|"lists code nothing in the project calls"| you
  g1["GAP: added code reaches review for hosts, not code"]:::gap
  unused -.- g1 -.- review
  classDef gap stroke:#d33,stroke-width:3px,color:#d33
```

| Part | How it's set up now | Lives in |
| --- | --- | --- |
| Workarounds | A dated entry warns on every build once its review date passes, its predicate turns true or its probe stops reproducing the breakage. | [Workarounds module](../../nix/workarounds.nix) |
| Needs | Each entry states an experience someone outside the project relies on and the components or locations that serve it. Kintsugi owns the schema, declared as `kintsugi.needs`. | [Needs module](https://github.com/Cody-W-Tucker/kintsugi) |
| Coverage report | Reads evaluated NixOS hosts, including `systemd-nix` units, then lists uncovered components, a needs tree and newly added components. | [Coverage in Kintsugi](https://github.com/Cody-W-Tucker/kintsugi) |
| Unused code | Lists Python, Go and JavaScript code nothing in the project calls, minus the `servedBy` names needs declare. | [Unused tool](../../tools/unused/) |
| Workarounds skill | Guides declaring an entry, writing an obsolescence predicate and probe, and acting on warnings. | [Workarounds skill](../../skills/kiwari-workarounds/) |

## Dated workarounds

A workaround carries its own expiry, so remaining debt announces itself.

- **What goes in:** reason, upstream link, review date, what breaks, removal steps, optional predicate, probe and kept need.
- **What comes out:** quiet builds while needed; past date or true predicate, warnings name files and steps; a failed probe reports fixed; invalid dates fail.
- **Who uses it:** anyone building a host, user or flake; warnings give the exact removal edit.
- **What it relies on:** `today` from flake date, `workaroundChecks` for flake-only, `workaroundProbes` for NixOS.
- **What you can change:** every field; delete once upstream fixes it.

## Coverage and unused code

The dependency graph stops at its edge; a need records why the outside still reaches in.

- **What goes in:** an experience, component names or locations, optional parent, and Kintsugi's optional objectives and alerts.
- **What comes out:** uncovered host components, including `systemd-nix` units, lost needs, a needs tree, and added or lost components from the merge base. Code nothing in the project calls is listed separately, minus `servedBy` names. A host whose components and needs cannot be read is named with Nix's error and the option being read, though it may still build.
- **Who uses it:** NixOS VPS review asks the person about added components and lost needs; review never edits a need. You read the unused list to delete dead code or declare a need. Workarounds and coverage read experience, servedBy, at and partOf; nothing in Kiwari acts on objectives or alerts.
- **What it relies on:** Git, flake evaluation for hosts, and `vulture`, `deadcode` or `knip` for code, each named when its dev shell lacks it.
- **What you can change:** declare beside the serving module, cover components by location, delete when unused.

## Gaps

| Gap | What it costs you | A way to close it |
| --- | --- | --- |
| Added code never reaches pipeline review. | `kin coverage --changed` compares NixOS hosts only, and only the NixOS VPS template tells review to run it; Python, Go or JavaScript code passes review unasked. | Add `kiwari unused` to the other templates' review instructions, so review raises unused code the way it raises added components. |
