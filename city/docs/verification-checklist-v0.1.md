# Verification and audit checklist v0.1

Status: **proposal, a checklist only.** Nothing changes here in the code, the `network/` configs
or the water design. Written 8 Dec 2026, after the reviews in PRs #6, #7, #10 and #11. Marked
**GUESS** where a choice still needs checking.

Those PRs cover the hardware bench tests: PR #7's go/no-go gates and PR #11's build order and wet
commissioning. This file lists everything else that still needs verifying or auditing:

- the parts that exist only as text so far (detection rules, network configs, schematics)
- the step from the repo to a real PLC program
- the repo itself
- event readiness

Most of it needs no hardware and can start now.

## In short

| # | Check | Why it matters | Hardware? | When |
|---|---|---|---|---|
| V1 | Detection rules built and tested on recorded traffic | Nothing yet shows the audience will see an alert | No | Now |
| V2 | Both PLC programs built in CLICK Programming Software, offline | The tests run on an emulator; the real programs have never been entered | No (a Windows PC) | Now |
| V3 | A licence, and secret scanning, for the public repo | The repo is public with no licence | No | Now |
| V4 | Automated tests on every PR, then a consistency pass after merging | 30 tests run only by hand | No | Now |
| V5 | Safety review of the redrawn schematics | "Never software-only" can only be checked against a drawing | No (drawings) | Before wiring |
| V6 | Network configs as reviewed files, then an isolation test | Only the IP plan exists | Yes, for the test | Before the network gate |
| V7 | Simulator fallback on the presenter laptop | Plan B if the board fails on the day | No | Before an event |
| V8 | Venue and logistics | Water and mains power in a public room | No | Before an event |
| V9 | Leave-clean checklist after each demo | The 2018 EAS card was left armed | No | After every event |
| V10 | One tracked list of GUESS items | 39 lines on `main`, up to 56 on an open branch | Some | Ongoing |
| V11 | A human read of PRs #6 to #11 | Four of them were written with Claude Code | No | Before merging |

## V1. Detection rules, tested on recorded traffic

**Why.** The Suricata rules W1 to W5 and the Zeek sketches Z1 to Z4 exist only in the appendix of
`water/docs/demo-scenarios.md` (W5 is added in PR #10). The tests in PR #10 show that each attack
works, but nothing shows that the monitoring sensor flags it, which is the point of a security
demo. PR #6 already found one sketch (Z3) that false-alarms in normal running (F5).

**How.**

1. Write the rules as files. The folder is still to agree (**GUESS**: `water/detection/`).
2. Run the one-PC simulator (`process_sim.py`, `clickplc.py`, `hmi.py`) and record traffic: one
   capture of 15 minutes of normal running, then one capture per scenario, driven by `vendor.py`.
3. Replay each capture with `zeek -r` and `suricata -r`.

**Addresses.** On one PC all traffic runs over 127.0.0.1. Rules keyed on the plan's addresses (W1's
"not from the HMI at 172.16.3.20", Z1's originator check) won't match it. Either run the pieces on
separate VMs with the plan's addresses, or rewrite the addresses in the captures (`tcprewrite`).

**Done when:**

- each scenario's capture raises its alert, and the normal capture raises none
- the captures are kept as regression tests for the rules
- the rules are re-checked on real captures after the CLICK bench test, because the real PLCs'
  polling timing will differ

## V2. Build both PLC programs in CLICK Programming Software, offline

**Why.** All 30 tests run on pyrung 0.22.0, a third-party CLICK emulator before its 1.0 release,
with pyclickplc 0.13.1. `water/plc/click/export.py` writes the files the CLICK software needs:

- `nicknames.csv`, imported through the Address Picker
- `main.csv`, pasted with ClickNick or entered by hand

That step has never been done. The gap between the emulator and the real firmware is PR #7
section 2; the 8,000-step limit is R4 in PR #6. CLICK Programming Software builds a project with
no PLC attached, so this needs a Windows PC, not the hardware.

**How.**

1. Create a project for the C2-01CPU with the same modules, in the same slots, as the kit it will
   run on (`water/docs/click-wiring-v0.1.md`). A mismatch faults the real CPU to STOP.
2. Import `nicknames.csv`, then enter `main.csv`, for PLC-100 and for the tower program.
3. Fix anything that won't compile, and note the step count against 8,000.
4. Note every instruction the emulator accepted but CLICK doesn't, or that had to be entered
   differently. Feed each one back into `plc100.py` or `tower.py` and the tests.
5. Commit the project files beside the CSVs, with the CLICK software version used and the commit
   of `plc100.py` they were built from.

**Done when:** both projects compile, the step counts are recorded, and the project files are in
the repo. Later, on hardware, make the test suite able to run against a real PLC over Modbus TCP.

## V3. The public repo: licence and secrets

**Licence.** The repo is public and has no `LICENSE` file. Without one, others can read it but
can't legally reuse it, and it's unclear who owns what contributors add. This is a team decision.
For example: MIT or Apache-2.0 for code, and CC BY 4.0 for documents, drawings and the board scan.
Also confirm the team may publish the board scan and photos.

**Secrets.** On 8 Dec 2026 every commit on every branch was searched with a pattern search, not a
full scanner. It looked for:

- password, passwd, PSK, passphrase, WPA, API key, secret or token values
- added files named like `.env`, PDFs, backups, configs or keys

None were found. Because the repo is public, add a real scanner (gitleaks) to CI (V4) or as a
pre-commit hook.

**Coming soon.** The router toggle in PR #10 (S6) will need EdgeOS credentials. Keep them local
under CONTRIBUTING, and ship the script with a `CHANGE_ME` example config.

**The old EAS SD card** still holds real credentials and the 2018 red team's reverse shell
(`emergency/docs/eas-proposal-v0.1.md`). Once anything still needed is copied off, wipe or destroy
it, and never put it back in a Pi. The salvage notes stay local.

**Done when:** a `LICENSE` is committed, a secret scanner runs on every PR, and the card is wiped.

## V4. Automated tests, then a consistency pass after merging

**Why.** There is no `.github/` folder. The 30 tests take about 4.5 minutes (274 s in PR #10) and
run only when someone runs them by hand.

**How.** Add a GitHub Actions workflow that:

- uses Python 3.13 and installs `water/software/requirements.txt`
- runs `python -m unittest discover -s tests` in `water/software`
- runs `python water/plc/click/export.py`, and fails on any finding or if the committed CSVs
  differ from a fresh export, so the CSVs can't go stale
- runs the secret scanner (V3)

**Merging.** Six PRs are open (#6 to #11). The only files more than one of them changes are the
README index tables: `water/README.md` (four PRs) and `city/README.md` (two, three with this one).
Those conflicts are small. After merging:

- run the tests again
- check the cross-references. The EAS plan and PR #8 read PLC-100's HR 0, HR 4 and HR 5; PR #10
  doesn't change those (checked 8 Dec 2026)
- clear the stale OpenPLC, ESP32 and Wi-Fi references (F7 in PR #6) and the stale sections of
  `water-system-v0.5.md` (PR #11)
- check that every doc is listed in its README

**Done when:** the workflow passes on `main` and is required for merging.

## V5. Safety review of the schematics

**Why.** The hardware safety functions are never removed or made software-only:

- the K1 chain
- K-FD
- HAND
- LSHH-201 and LSHH-301

That can only be checked against a drawing. `drawings/pump-station-schematic` and
`drawings/tank-site-schematic` still show the ESP32 relay boards (PR #11), and F1, the shared relay
common, changes the wiring.

**How.** Redraw the schematics for the CLICK build. Then a reviewer who didn't draw them checks:

- each safety function, traced to its wires and contacts. It must still work with every PLC
  unpowered or in STOP
- each fuse against the wire it protects and the load behind it
- GFCI on the mains strip, every mains part enclosed, and only 12 V DC on the board
- electronics above or away from the water, drip loops on cables, a spill tray under the tanks and
  pump

Ideally the reviewer has electrical experience.

**Done when:** the reviewer signs off in the PR and the marked-up drawings are committed.

## V6. Network configs as files, then an isolation test

**Why.** Only `network/docs/ip-plan-v0.1.md` exists. No router or switch config has been written.

**Write and review, as files, with `CHANGE_ME` for every password:**

- EdgeRouter X #1: VLAN 30, gateway 172.16.3.1, default deny, the vendor rule off by default
- EdgeRouter X #2: the vendor site
- the switch: VLANs, the hypervisor trunk, and a mirror of PLC-100's port (PR #10, S8)

**Legacy configs.** The routers and the switch still hold their 2018 configs. Copy only the
addresses and VLAN numbers (an open item in the IP plan). Then factory-reset each one and load the
reviewed config, so no 2018 accounts, rules or red-team changes carry over. Note each device's
firmware version, and update it first if a newer release exists (**GUESS**: the gear may be well
behind).

**The isolation test, on the gear:**

- no route from any demo subnet to the internet or the venue network
- the hypervisor and presenter laptops' Wi-Fi off, or at least not joined to the venue
- with the vendor rule off, 10.99.0.50 can't reach 172.16.3.50
- only the flows in the IP plan get through
- the mirror port sees PLC-100's traffic

**Done when:** the configs are committed (no secrets) and the test results are recorded beside
them.

## V7. Simulator fallback on the presenter laptop

**Why.** `water/software/start_demo.bat` runs the simulator, the three emulated PLCs and the HMI on
one PC. That is the plan B if the board fails on the day.

**How.**

1. Install it on the actual presenter laptop beforehand. The demo network has no internet by
   design, so nothing can be downloaded at the venue.
2. Rehearse switching to it partway through a session, and time it.
3. List which scenarios still work in fallback. The HMI and the attacks work, but the tanks don't
   move, and detection needs V1's address fix to see the simulator's traffic.

**Done when:** the switch has been timed in a rehearsal and the fallback list is written down.

## V8. Venue and logistics

- Ask about the venue's rules for water and mains power near equipment. Some venues may ask for an
  electrical check (**GUESS**).
- Find out where the outlets are and how far away. Use one GFCI strip.
- Bring a spill tray and towels.
- Know where the fill water comes from and where it drains. Drain the tanks before transport.
- Allow set-up and tear-down time, including the refills from PR #10 (S4).
- Point a camera at the towers for the projector (PR #10, S8).

**Done when:** a one-page event checklist exists in `water/docs/`.

## V9. Leave-clean checklist after each demo

After every event:

- `baseline.py check` comes back clean, or `baseline.py apply` then check again
- the vendor rule is off on EdgeRouter X #1
- VENDOR_TEST is off. With PR #10 a power cycle clears it, but every other setting survives one
  (S2), which is why `baseline.py check` comes first
- no credentials, and no captures with anything private, are left on the laptops
- EAS scenarios E3 and E4 are switched off, once the EAS exists

The 2018 EAS SD card is what happens without a checklist: a reverse shell was still on it years
later.

**Done when:** the checklist is in the water README or the V8 event checklist, and gets ticked
after each event.

## V10. One tracked list of GUESS items

Lines marked GUESS in Markdown files, counted 8 Dec 2026:

| Branch | Lines |
|---|---|
| `main` | 39 |
| `water/scenario-review` (#10) | 41 |
| `city/water-network-audit` (#6) | 40 |
| `water/v1-execution-risks` (#7) | 39 |
| `city/cross-sector-links` (#8) | 49 |
| `water/parts-list` (#9) | 53 |
| `water/hardware-build-overview` (#11) | 56 |

Turn them into one list, as issues or a table, with an owner for each and what settles it: M1, the
CLICK bench test, the venue, or a team decision. Most are settled by the wet bench test (M1). These
aren't:

- the siren loudness
- the scenario timings after re-timing
- the EAS's 30-second confirm window
- the VLAN numbers

**Done when:** every GUESS has an owner, and settled ones are removed from the docs.

## V11. A human read of PRs #6 to #11

PRs #8 to #11 were written with Claude Code; #6 and #7 don't say. A team member who didn't write a
PR should read it before it merges. Focus on:

- numbers that will be repeated to an audience
- safety claims
- GUESS items that have crept into the text as fact

The two real incidents the docs cite match public accounts: the Dallas sirens in April 2017 (all
156 set off) and the Hawaii false missile alert in January 2018.

**Done when:** each PR has a human review before merging.

## How this list was checked (8 Dec 2026)

- **Secrets:** a pattern search of every commit on every branch, as in V3. Nothing found.
- **HR 0, HR 4 and HR 5:** unchanged by PR #10's `TAG_MAP.md` diff.
- **Files changed by more than one open PR:** only the two README tables.
- **GUESS lines:** counted per branch, as in V10.
- **Repo settings:** public, no `LICENSE`, no `.github/`.
- **Not re-checked here:** the unit tests (PR #10 ran them: 30 of 30 pass) and anything on
  hardware.

## Open decisions

- [ ] Which licence or licences (V3)?
- [ ] Where the detection rule files live (V1).
- [ ] Commit the CLICK project files (binary, small) to the repo (V2)?
- [ ] GitHub Actions, required for merging (V4)?
- [ ] Who reviews the redrawn schematics (V5)?
- [ ] Who owns the GUESS list (V10)?
