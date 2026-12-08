<!-- Markdown copy of the living doc https://claude.ai/artifact/7qxQYhgh94QBykQCRzXGaV (revision 65) as of 2026-12-06. The doc is the source of truth. Edited in the repo on 2026-12-08 by the scenario review (water/docs/scenario-review-v0.1.md): fold those edits into the living doc. -->

# Water Station Demo: Presenter Script & Scenario Design

Dec 5, 2026 · @Gregory

## Overview

The demo runs five scripted scenarios on one water station in about 20 minutes: normal operation, unauthorized control, a frozen display, loss of supervision, and recovery. Every attack is a script the presenter fires from a console, on an isolated network, so each run is repeatable. The audience is CPT 174 classmates and possibly a general audience, so the talk stays understandable without OT background; the technical detail (Modbus function codes, Zeek and Suricata rules) comes as optional asides.

**Story arc.** The audience first learns what normal looks like (towers filling between their floats, one HMI polling once a second). Then the operator screen goes dark and the station keeps running on its own. A "vendor" account then takes control: it freezes one tower on screen and stops the pump, so the tower visibly drains while the screen says it is fine. Finally the operator detects, contains, and recovers using local control.

**Running order (proposed by the scenario review, 8 Dec).** Scenarios 1, 4, then 2 and 3 as one attack, then 5. Scenario 4 runs while the towers are full; the attack freezes Tank A's display before it stops the pump; recovery follows straight on and refills the towers, so nothing needs re-staging. Run back to back as 1-2-3-4-5, scenario 2 drains Tank A to its floor before scenario 3 can start, and both towers need 2-3 minutes of refilling before scenario 4. Timings in this doc come from the simulator at the GUESS flows; re-time them after the wet bench gate (M1).

**Before every demo and rehearsal.** Run `python baseline.py check` (and `apply` if it reports differences) from the HMI machine. PLC-100 keeps its requests and settings in retentive memory, so neither a power cycle nor a VM snapshot rollback undoes an earlier attack.

**Station setup.** One reservoir and pump (P-101) fill two sector water towers, Tank A (west) and Tank B (east), one at a time. Each tower drains by gravity back to the reservoir as town demand. The towers are **float-only**: each has floats at 15 mm (sector lights and emergency floor), 45 mm (fill start), 100 mm (fill stop) and 115 mm (high-high hard trip). There is no analog level sensor, so the screen shows which band the water is in, not a smooth level. The controllers are three **AutomationDirect CLICK PLUS** PLCs. PLC-100 at the pump station runs the control program and serves the HMI on port 502; it reads and writes the two tower PLCs (PLC-200, PLC-300) with Send/Receive over Modbus TCP. The presenter laptop is the HMI and the monitoring station, fed by a mirror port on the managed switch.

**Source of truth.** Addresses, alarm bits and defaults come from `water/plc/TAG_MAP.md` in the repo. This doc tracks it; if they ever disagree, TAG_MAP.md wins. The registers each scenario touches are listed in the scenario below.

**Guesses to confirm.** Marked *(guess)* below. Addresses follow the IP plan (network/docs/ip-plan-v0.1.md): water VLAN 30, 172.16.3.0/24. The vendor host sits behind EdgeRouter X #2 (the "vendor site") and is routed, not NATed, through EdgeRouter X #1, so its own IP shows in the traffic. The register map itself is now settled.

### Hosts

| Host | IP | Role |
| --- | --- | --- |
| PLC-100 controller and pump station (CLICK PLUS) | 172.16.3.50, Modbus TCP 502 | Modbus server to the HMI; Modbus client of the tower PLCs; reservoir floats, flow, pump relay, beacon, horn |
| PLC-200 / PLC-300 (Tank A / B, CLICK PLUS) | 172.16.3.52 / .53:502 | Tower floats and fill/supply valves; Modbus server to PLC-100 |
| HMI (presenter laptop) | 172.16.3.20 | Polls the controller once a second and writes a heartbeat; the only allowed writer |
| Sensor (Zeek + Suricata VM) | mirror port, no IP | Watches all OT traffic from the switch mirror of the PLC and Wi-Fi access point ports |
| Vendor remote access | 10.99.0.50 | Attacker for scenarios 2 and 3, behind EdgeRouter X #2, reached through a "vendor" rule on EdgeRouter X #1 that is off by default |
| EdgeRouter X #1 (gateway, firewall) | 172.16.3.1 | Water VLAN 30 gateway; holds the vendor rule. HMI-to-PLC and PLC-to-PLC traffic stays on the switch and never crosses it |

On one PC with no hardware, the simulator uses 127.0.0.1: the emulated PLC-100 on 5020 (tower PLCs 5032 and 5033), simulated field I/O on 5021 to 5023, presenter panel on 5029. The scenario commands below use the real network; for a laptop rehearsal, change the host to 127.0.0.1 and the port to 5020.

### Registers the scenarios use

CLICK serves a fixed Modbus map: holding register `n` is data register DS(n+1), coil 16384 + n is control relay C(n+1), coils from 8192 are the Y outputs and discrete inputs from 0 are the X inputs. Status the HMI reads sits in holding registers 0 to 26; requests the HMI writes sit in 1024 and up, the same numbers as the earlier OpenPLC build. Each site's raw I/O is mirrored for the HMI as coils 17384 to 17407 (outputs, C1001-C1024) and 17484 to 17507 (inputs, C1101-C1124). Full list in [TAG_MAP.md](https://github.com/butgreg/cyber-city/blob/main/water/plc/TAG_MAP.md).

| HR | Name | Used by | Meaning |
| --- | --- | --- | --- |
| 1 | MODE | status | 0 Off, 1 Auto, 2 Manual (Hand shows as 2) |
| 2 | LOCAL | status | 1 = LOCAL, every HMI write is put back |
| 4 | ALARMS1 | status | tank alarms, Tank A bits 0 to 7, Tank B bits 8 to 15; VENDOR\_TEST hides the LOW bit here |
| 10 / 11 | BAND\_A / BAND\_B | status | tower band 0 to 4; frozen by VENDOR\_TEST |
| 25 | FLOATS | status | HMI-facing float bits; frozen by VENDOR\_TEST |
| 1024 | HMI\_HEARTBEAT | HMI write | changing count; stale 5 s = HMI lost |
| 1025 | MODE\_REQUEST | HMI write | 0 Off, 1 Auto, 2 Manual |
| 1026 | MANUAL\_PUMP | HMI write | 0/1, Manual only |
| 1029 / 1030 | ACK / RESET | HMI write | write 1; ACK silences the horn only |
| 1034 | VENDOR\_TEST | HMI write | **deliberate weakness** for scenario 3: 1 = Tank A, 2 = Tank B |

VENDOR\_TEST mimics the test or simulation modes real vendors leave in field devices. Because the beacon uses the real alarms, VENDOR\_TEST cannot turn it off; that is what makes scenario 3 work.

## Scenario 1: Normal operation (about 3 min)

Both towers cycle on their own, filling one at a time between the 45 mm and 100 mm floats, while one HMI reads the controller once a second. This is the baseline every later scenario breaks.

|  | Detail |
| --- | --- |
| Injection | None. In the simulator, `python panel.py status` and `panel.py demand a 300` set the scene (west sector uses twice the water). On the board, open Tank A's demand valve HV-203 further before the demo. Keep any demand step below fill − (fill − learned demand) / 1.5, about 368 mL/min in the simulator: a bigger step false-trips the flow-mismatch leak trip (ALARMS2 bit 12) and latches the pump off (scenario review S3). |
| Towers | A tower calls when its 45 mm float goes dry; the pump fills it to the 100 mm float, then stops. Priority tower first. Mark the float heights on a clear tower. |
| Screen | Both towers' bands, which tower is filling, pump state, mode AUTO, comms OK, no alarms. |
| Modbus traffic | Two flows. HMI 172.16.3.20 to the controller once a second: FC 3 reads of HR 0 to 26, FC 1 reads of the coil mirrors, and one FC 6 heartbeat write to HR 1024. PLC-100 to the two tower PLCs (172.16.3.52, .53), round robin about once a second each: FC 1 reads of tower status coils and FC 15 writes of the fill, supply and heartbeat coils. |
| Detection idea | Record the baseline: one HMI client whose only write is the heartbeat at HR 1024, plus two PLC-100-to-tower flows. Zeek `modbus.log` and ICSNPP `modbus_detailed.log` show them. Everything later is a departure from this. |

**Presenter script**

1. "These are our two water towers, one for the west side of town, one for the east. The pump fills whichever is low, one at a time, and the town draws water back out by gravity."
2. Point at the float marks on a clear tower. "The controller starts the pump when the water drops to this float and stops at this one. Nobody touches it."
3. Wait for one fill. "The screen and the towers agree. Hold onto that, because it's about to stop being true."
4. Switch the laptop to the Zeek view. "Here's every message on this network. The operator screen asks for status once a second and says 'I'm still here.' The controller talks to the three field units. That's all."

**Talking points**

- Industrial protocols like Modbus have no login and no encryption. Anything that can reach port 502 can read or write.
- In OT, knowing normal is most of detection: a short allowlist of who talks to whom and with which functions.
- Point out the lamp on each tower (XL-203, XL-303): it is wired straight to the tower's 45 mm float and lights for a few seconds each time the tower calls for water. In scenario 3 it stays on.
- The Local/Remote and Hand-Off-Auto switches at the pump station, and the hard-wired float protection, are part of the design, not afterthoughts.
- Station protection the scenarios run alongside (damage review, 6 Dec): HAND is hold-to-run and springs back to OFF. Every pump trip latches until RESET on the HMI or Hand-Off-Auto to OFF: an E-stop, the board lifted, a wet drip tray, a fill timeout, a flow mismatch or a low reservoir (ALARMS2 bits 11 to 14). If a rehearsal or a scenario trips the pump, press RESET before the next one, or the towers will not refill. In LOCAL a remote RESET is put back, but HOA to OFF still resets. HR 26 SAFE\_TO\_LIFT tells the crew when the board can be lifted. If PLC-100 stops talking, each tower PLC closes its fill valve on its own after 5 s, which drops FD and stops the pump. A CLICK in STOP turns all its outputs off.

## Scenario 2: Unauthorized control via vendor account (about 4 min)

A script on the "vendor" host uses a stolen remote-access login to switch the station to Manual and stop the pump; the towers drain under town demand and the HMI honestly shows what happened.

|  | Detail |
| --- | --- |
| Injection | Console button "Vendor login" enables the vendor rule on EdgeRouter X #1 (10.99.0.50 to 172.16.3.50 port 502), then runs `python vendor.py stop` on the vendor host (in the proposed running order, `vendor.py attack a` runs scenarios 2 and 3 as one attack). The script writes HR 1025 (MODE\_REQUEST) = 2 (Manual), then HR 1026 (MANUAL\_PUMP) = 0. The pump stops and neither tower fills. *(guess: the rule is pre-staged and toggled by the script, standing in for a stolen VPN or remote-support login)* PLC-100 answers the routed vendor host only if its gateway is set to 172.16.3.1 (software README, loading step 5). |
| Towers | With the pump held off, both towers fall under demand, past the 45 mm fill-start float and toward the 15 mm emergency floor. |
| Screen | Mode changes to MANUAL, pump OFF, bands dropping, then a LOW alarm on the first tower to reach it. The event log shows "mode changed" with no operator action. |
| Modbus traffic | New TCP session from 10.99.0.50 to port 502. FC 6 write single register, address 1025, value 2. FC 6 write single register, address 1026, value 0. The HMI keeps polling and reads the new mode. |
| Detection idea | Suricata: any Modbus write not from the HMI (rule W1 in the appendix). Zeek: a new originator to port 502 in `conn.log`, and `modbus_detailed.log` rows with WRITE functions from that host. |

The CLICK's project password protects the programming connection, not Modbus TCP, so the attack is the Modbus write itself, which needs no login at all.

**Presenter script**

1. "Our pump vendor has a remote login so they can help at 2 a.m. Their password was reused on another site that got breached."
2. Press "Vendor login". "I'm now the attacker, on the vendor's account."
3. Point at the pump as it stops and the towers start to fall. "Two messages. Switch it to manual, then tell it the pump is off."
4. Point at the screen. "The screen isn't lying yet. It says manual, pump off. If an operator is watching, they'd see it."
5. Switch to the Suricata alert. "And the network sensor sees a computer that has never written to this controller suddenly writing to it."
6. In the proposed running order the test mode was set before the pump stopped, so this flows straight into scenario 3. Run separately, scenario 3 needs the towers refilled first (about 2-3 minutes): Tank A reaches its 15 mm floor about 3.5 minutes after the pump stops.

**Talking points**

- Third-party remote access is a leading way into water systems. Ask: is it always on, shared, protected by MFA, logged?
- The attacker didn't need a vulnerability or a password on the controller. Modbus does what any client tells it.
- Detection worked because the baseline had one writer. Where real plants have many writers, this rule gets noisy.
- Stopping the pump is visible. The next attacker step is to hide it.

## Scenario 3: Misleading display with a frozen level (about 4 min)

The attacker turns on the controller's vendor test mode for one tower, so its band and floats freeze on the HMI and its low alarm is hidden there; the screen says that tower is fine while it visibly drains, and a float-wired lamp exposes the lie.

|  | Detail |
| --- | --- |
| Injection | Console button "Hide it" runs `python vendor.py attack a` from 10.99.0.50. It waits until Tank A has just finished a fill, writes HR 1034 (VENDOR\_TEST) = 1 (Tank A), then stops the pump as in scenario 2. The program freezes Tank A's BAND\_A (HR 10) and its bits in FLOATS (HR 25) at their last values on the HMI, and masks Tank A's LOW bit in ALARMS1 (HR 4). Control keeps using the real floats. |
| Towers | Tank A drains under demand, visibly, past its 45 mm float and toward the 15 mm floor. The float-wired lamp XL-203, on Tank A's 45 mm float, lights when the water passes it. |
| Screen | Tank A's band and floats frozen at a normal-looking step, no LOW alarm on Tank A. The rest of the screen is not normal: MANUAL, pump OFF, Tank B draining and later LOW, and the beacon on. Only Tank A lies, so the presenter's line is "the screen says *this tower* is fine". VENDOR\_TEST hides only LOW, so Tank A's EMERGENCY alarm (and the west lights going out) appears near the end. |
| Timing | Simulator, 150 mL/min per sector, from Tank A 69 mm and Tank B 86 mm: XL-203 lights at about 80 s, XL-303 at 125 s, the beacon at 170 s, Tank B LOW on the HMI at 215 s, Tank A EMERGENCY on the HMI at 220 s. The lamp always comes before the beacon (`test_combined_attack_lamp_lights_before_the_beacon`). |
| Modbus traffic | FC 6 write to HR 1034 (value 1), then the scenario 2 writes, all from 10.99.0.50. After that, every FC 3 status read carries the same BAND\_A and FLOATS bits for Tank A while the PLC-100 reads of PLC-200 show the floats actually changing. |
| Detection idea | Suricata: write to HR 1034 from any host (rule W2). Zeek physics check: flag when BAND\_A is unchanged for 30 polls while the pump is off and Tank A is calling, or compare the HMI-facing band with PLC-200's raw floats on the same wire (sketch Z3). The lamp XL-203 is the out-of-band check. |

**Presenter script**

1. "Stopping the pump got noticed. So the attacker turns on a vendor test mode that most operators don't know exists."
2. Press "Hide it". Ask the audience: "What does the screen say about the west tower? What does the tower itself say?"
3. Let them notice the gap. "An operator in a control room 20 miles away only has the screen, and the screen says this tower is fine."
4. Point at the lamp as it lights. "This lamp is wired straight to a float in the tower. No computer, no network. Software can't turn it off."
5. Show the Zeek notice. "The sensor caught the write to the test-mode register, and it noticed the west tower's level hasn't moved while the east tower's has. Real water moves."

**Talking points**

- This mirrors real ICS attacks that replayed normal values to operators while changing the process, such as Stuxnet.
- Independent indication catches what the screen hides. Here it's a lamp wired only to a float, which no network write can reach.
- Hidden test, simulation and debug modes in field devices are part of the attack surface. Ask vendors what's in yours.
- Detection can check physics, not just packets: a value that should change and doesn't, or two readings of the same thing that disagree.
- The beacon still fires too. The controller runs it from the real alarms, so the vendor test mode can freeze the screen but not silence the station.

### Making scenario 3 honest: options

As built today, two things break the scenario 3 reveal. The beacon is a relay output at the pump station, so any network client can silence it by sending ACK. The controller also still raises the low-level alarm while the level display is frozen. The towers now use floats only, at 15 mm (service lights), 45 mm (fill start), 100 mm (fill stop) and 115 mm (high-high). So "freeze the level" now means holding the HMI's float bits, or the step level built from them, at a normal-looking step.

Decided (2026-12-05): options 1 + 4 + 5. The lamps are in the wiring plan as XL-203 (Tower A) and XL-303 (Tower B). That means a lamp on each tower's 45 mm float, the controller fix, and test mode hiding the alarm. It costs about $4 for both towers and makes the line "software can't lie to it" true. Prices are rough estimates, not checked carts.

| # | Option | Rough cost | Can the network silence it? | Trade-offs |
| --- | --- | --- | --- | --- |
| 1 | **Lamp on the 45 mm fill-start float.** The same float that feeds the tower PLC input also switches a 12V LED or buzzer, in parallel. There's no relay, PLC or code in the lamp's path. | \~$2 per tower (LED/buzzer + resistor) | No | Truly independent, and it needs no new float. It trips about halfway down, so the reveal comes early in scenario 3. It can't be acknowledged, so it stays on until the level recovers. Check the float's contact rating covers both loads (an LED draws about 20 mA). |
| 2 | **Lamp on the 15 mm float.** Use the float that already drives the service lights. | \~$2 per tower | No | The service lights already do this, but they trip near the bottom, which the review says is late. The audience waits most of the scenario. |
| 3 | **Level scale or sight tube.** A printed scale on a clear tower, or a clear tube teed off the tower base beside an opaque tower. | \~$1 for a scale, \~$5 for a tube | No | Passive and honest, and shows level continuously. It's hard to read from the back of a room, and a tube adds a leak point. |
| 4 | **Controller fix (no hardware).** ACK only silences the buzzer; the beacon light stays on while the condition is present. ACK and RESET are refused in LOCAL. | $0 | Yes, by an attacker inside the controller | Fixes review findings C2 and M4 in code. On its own the beacon is still software, so the script must stop saying "software can't lie to it". |
| 5 | **Test mode also hides the low alarm.** VENDOR\_TEST masks the low-level alarm on the HMI as well as freezing the float bits. | $0 | n/a | Gives a clean "screen says all is well" moment. The other choice keeps the alarm visible as a clue for sharp-eyed viewers, but that muddies the story. |
| 6 | **Local float indicator LEDs on the field device.** The PLC's input LEDs show its own float inputs. | \~$2 | Only by attacking the field device directly | Shows "field device vs control room" well. It's still a device the network reaches, and it's a second display people have to read. |
| 7 | **Mechanical float flag.** A float on a rod raises a flag above the tower roof, like a target-board gauge on a real tank. | \~$1 printed | No | Very visible from a distance. It needs a roof hole and a guide, and can stick. |

With options 1 and 5, scenario 3 plays like this. The screen shows 60% and no alarms. The tower visibly drains. Then a lamp wired only to a float lights up, and nothing on the network can turn it off.

### Option: a quieter attack (scenario review S5, not built)

Stay in AUTO and write VENDOR\_TEST = 1 and FILL\_ENABLE\_A = 0 (HR 1031). Tank A stops calling, so there is no LOW alarm and no beacon; the pump keeps cycling Tank B as normal, and the float lamp XL-203 is the only sign until the west lights go out. It needs the test mode to hide Tank A's fill-enable button on the HMI as well, and the beacon no longer fires during the attack. For the team to decide.

## Scenario 4: Loss of supervision (about 3 min)

The operator screen loses contact with the controller, and the station keeps cycling the tank on its own while a communications alarm makes the loss obvious.

|  | Detail |
| --- | --- |
| Injection | Start from baseline (Auto). The presenter physically unplugs the HMI's Ethernet cable at the switch, so the audience sees the cause. Backup: console button that disables the HMI's port on the Ubiquiti switch. A rule on the router would not work, because the HMI and the PLC share VLAN 30 and their traffic never crosses it. If the HMI runs as a VM on the Proxmox host (IP plan), its VLAN 30 traffic shares the host's trunk cable with the vendor VLAN and the management network, so pulling that cable or disabling its switch port also cuts the vendor host and the Zeek web UI. Then either take the HMI VM's link down from the console (Proxmox `link_down=1` on its network device; the mirror NIC stays up, so Z2 still fires), or run `hmi.py` on its own small box with its own cable if the cable pull should stay visible. |
| Towers | No change. Both keep cycling between their floats. |
| Screen | After 3 missed polls, a red COMMS LOST banner, values grey with "last updated" time. Inside the controller the heartbeat at HR 1024 stops changing; after 5 s the program raises HMI comms lost (ALARMS2 bit 10) and sets bit 3 in COMMS (HR 22). If the station was in remote Manual, it drops to Auto. |
| Modbus traffic | Polls and heartbeat writes from 172.16.3.20 stop. The TCP session ends (RST or idle timeout). The PLC-100-to-tower flows carry on unchanged, which is the point. When the cable goes back in, a new session starts and polls resume. |
| Detection idea | Detect absence: a Zeek script that tracks the last heartbeat write to HR 1024 and raises a notice after 10 s of silence (sketch Z2). Pair with the controller's own HMI-comms alarm. |

**Presenter script**

1. "What if the attacker, or a backhoe, cuts the link between the control room and the station?"
2. Unplug the cable and hold it up. "The operator is blind."
3. Point at the towers. "But the water system doesn't care. The controller at the site still knows the rules and keeps both towers full."
4. Wait for a fill to start or stop. "That's local control. The screen supervises; it doesn't run the plant."
5. Plug back in. "Comms restored, and the screen catches up. Now we know what we missed."

**Talking points**

- Designing for comms loss is a choice: the controller keeps running Auto locally rather than freezing or shutting down.
- This design drops a remote Manual run back to Auto after 5 s without the HMI, because nobody is watching it. That also quietly undoes a scenario 2 attack, which is worth pointing out.
- Silence is a signal. Many monitoring setups only alert on bad traffic and miss missing traffic.
- Availability matters more than confidentiality in OT, which flips the usual IT priority order.

## Scenario 5: Recovery (about 5 min)

The operator cuts off the vendor path, takes local control at the panel, restores the known-good configuration, and proves the process is healthy by checking the tank, not just the screen.

**Starting state.** Recovery needs the compromise in place. In the proposed running order (1, 4, 2+3, 5) it follows the combined attack directly, so nothing needs re-staging. Run in the order 1 to 5, the console button "Re-stage compromise" re-runs `vendor.py attack a --now` after scenario 4.

|  | Detail |
| --- | --- |
| Injection | Presenter actions, in this order. (1) Contain: console button "Revoke vendor" disables the router rule and the vendor account. (2) Local: flip the LOCAL/REMOTE toggle (SIM toggle 1 on PLC-100) to LOCAL. The program now runs on operating settings written into the program itself: AUTO, both fills and supplies on, test mode off. It ignores remote requests, ACK and RESET, and a write to its internal copy of the requests (HR 2024-2063) cannot change them either. This step clears VENDOR\_TEST. (3) Check: from the HMI machine run `python baseline.py check`, which compares PLC-100's requests, settings and internal copy with `golden.json` and prints a fingerprint. A CLICK software project compare shows the program is unchanged, but the attack changed data, not the program, so the compare alone would report a match. (3b) Harden, optionally: turn on the CLICK's Modbus TCP IP allow-list so only 172.16.3.20 and the tower PLCs are accepted (if the firmware offers one). (4) Verify: watch the towers. (5) Return the toggle to REMOTE; if step 3 showed differences, run `python baseline.py apply`. |
| Towers | In Auto the pump refills the low tower and the bands climb. The lamp XL-203 clears when Tank A passes its 45 mm float. |
| Screen | Tank A's band jumps from the frozen value to the real one the moment the toggle goes to LOCAL. Mode shows AUTO with LOCAL. The baseline check's fingerprint matches the known-good file. |
| Modbus traffic | The vendor script keeps retrying: the router now drops it (TCP SYNs with no reply). PLC-100 does not refuse writes in LOCAL with a Modbus exception; it accepts them and the program copies the active value back on the next scan, so the HMI reads back the old value. The restore writes come only from 172.16.3.20. Reads continue as in baseline. |
| Detection idea | Zeek `conn.log` shows the blocked vendor attempts (S0 state). Confirm the post-recovery traffic matches the scenario 1 baseline again. Optional: flag "ignored writes", where a write to HR 1025 is followed by a read showing a different value (Z4). |

**Presenter script**

1. "The alerts fired. Step one isn't fixing the pump, it's closing the door." Press "Revoke vendor".
2. Flip the LOCAL toggle. "Now the station runs on settings built into its program. It ignores remote commands, even an acknowledge or a reset." Point at the screen jump. "There's the real level for the west tower. The screen had it frozen while the tower was nearly empty."
3. Point to the vendor terminal still retrying. "The attacker is still trying, and getting nothing."
4. Run the baseline check. "We don't trust the current settings or even the program. We compare them with what we saved before the incident and check the fingerprint matches. The program never changed: the attack only changed settings, which is why checking the program alone isn't enough."
5. Watch the pump refill the low tower and the lamp go out.
6. Flip the toggle back to REMOTE. "We trust the screen again only after the tower agrees with it."

**Talking points**

- Recovery order: contain, take local control, restore known-good, verify physically, then return to normal.
- Recovery depends on preparation: a saved configuration and program, a way to cut remote access fast, and staff who can run the station by hand.
- Say honestly what LOCAL is: a software lock in a PLC whose whole memory is writable over Modbus. The operating requests now come from constants in the program, which no write can reach, but settings such as timers can still be changed within their limits by a write to the PLC's internal copy (detection rule W5 catches that), and in REMOTE every request is open to any client. Real sites back local control with hardware.
- Afterwards: rotate shared passwords, require MFA and time-limited vendor access, lock down or remove the test mode, and keep the detections from this demo.
- Ties to EPA and CISA guidance for water systems on remote access and exposed HMIs. *(guess: a slide citing a specific advisory may help)*

## Detection appendix

These are starting sketches against the final TAG\_MAP.md addresses and the IP plan's addresses; none has been run yet. Suricata's Modbus parser is usually off by default, so check that `app-layer.protocols.modbus.enabled` is `yes` in `suricata.yaml`. Keyword syntax is from the [Suricata Modbus keyword docs](https://docs.suricata.io/en/latest/rules/modbus-keyword.html); Zeek log names are from [ICSNPP-Modbus](https://packages.zeek.org/packages/view/c828dd70-9348-11eb-81e7-0a598146b5c6).

**Suricata W1, any write not from the HMI (scenarios 2 and 3)**

```
alert modbus !172.16.3.20 any -> 172.16.3.50 502 (msg:"WATER Modbus write from non-HMI host"; flow:to_server,established; modbus: access write; classtype:attempted-admin; sid:9100001; rev:1;)
```

**Suricata W2, write to the vendor test register (scenario 3)**

```
alert modbus any any -> 172.16.3.50 502 (msg:"WATER write to VENDOR_TEST HR1034"; flow:to_server,established; modbus: access write holding, address 1034; classtype:attempted-admin; sid:9100002; rev:1;)
```

W2 keys on the request's start address, so a block write (FC 16) that starts below HR 1034 and covers it, or a write to PLC-100's internal copy at HR 2034, does not match; W1 and W5 still catch those.

**Suricata W3, any coil write to PLC-100 (bonus)**

The HMI writes only holding registers, so any coil write to PLC-100 (Y outputs from 8192, C bits and the HMI mirrors from 16384) is unexpected.

```
alert modbus any any -> 172.16.3.50 502 (msg:"WATER coil write to PLC-100"; flow:to_server,established; modbus: access write coils; classtype:attempted-admin; sid:9100003; rev:1;)
```

**Suricata W4, a tower PLC written by anything but PLC-100**

Only PLC-100 writes the tower PLCs' fill, supply and heartbeat coils. A write from any other host can open a fill valve until PLC-100's next Send puts it back, about a second later.

```
alert modbus !172.16.3.50 any -> [172.16.3.52,172.16.3.53] 502 (msg:"WATER tower PLC written by a host other than PLC-100"; flow:to_server,established; modbus: access write; classtype:attempted-admin; sid:9100004; rev:1;)
```

**Suricata W5, a write outside the HMI request block (scenario review S1)**

The HMI writes only HR 1024-1063. A write anywhere else on PLC-100, from any host including the HMI, is unexpected: the internal copy of the requests (HR 2024-2063), the status registers, the counters. This also covers a compromised HMI, which W1 does not.

```
alert modbus any any -> 172.16.3.50 502 (msg:"WATER write below the HMI request block"; flow:to_server,established; modbus: access write holding, address <1024; classtype:attempted-admin; sid:9100005; rev:1;)
alert modbus any any -> 172.16.3.50 502 (msg:"WATER write above the HMI request block"; flow:to_server,established; modbus: access write holding, address >1063; classtype:attempted-admin; sid:9100006; rev:1;)
```

The CLICK project password guards the programming software, not Modbus, so watch the Modbus writes.

**Where to mirror.** Every flow scenarios 1 to 5 use touches PLC-100 (the HMI, the vendor host, and PLC-100's Send/Receive to the towers), so one mirror of PLC-100's switch port is enough for W1-W3, W5 and Z1-Z4. Only W4 needs the tower PLC ports.

**Zeek Z1, new Modbus client (scenario 2).** Alert on any `conn.log` originator to 172.16.3.50 port 502 other than 172.16.3.20, and on `modbus_detailed.log` rows whose `func` starts with WRITE from that host.

**Zeek Z2, HMI heartbeat stopped (scenario 4)**

```
module WaterOT;
export { redef enum Notice::Type += { HMI_Silent, Band_Frozen }; }

const hmi = 172.16.3.20;
const hb_addr = 1024;
global last_hb: time = network_time();
global alerted = F;

event modbus_write_single_register_request(c: connection, headers: ModbusHeaders, address: count, value: count)
    {
    if ( c$id$orig_h == hmi && address == hb_addr ) { last_hb = network_time(); alerted = F; }
    }

event check_silence()
    {
    if ( ! alerted && network_time() - last_hb > 10 sec )
        {
        NOTICE([$note=HMI_Silent, $msg="No HMI heartbeat for 10s"]);
        alerted = T;
        }
    schedule 5 sec { check_silence() };
    }

event zeek_init() { schedule 5 sec { check_silence() }; }
```

**Zeek Z3, HMI-facing band frozen (scenario 3)**

```
global last_band = 0;
global same_count = 0;

event modbus_read_holding_registers_response(c: connection, headers: ModbusHeaders, registers: ModbusRegisters)
    {
    # The status block HR 0-26 is the only 27-register read the HMI makes.
    # BAND_A is HR 10, so registers[10] here.
    if ( c$id$orig_h != WaterOT::hmi || |registers| != 27 ) return;
    if ( registers[10] == last_band ) ++same_count; else same_count = 0;
    last_band = registers[10];
    if ( same_count == 30 )
        NOTICE([$note=WaterOT::Band_Frozen, $conn=c, $msg=fmt("Tank A band stuck at %d for 30 polls", last_band)]);
    }
```

Z2 and Z3 go in one script file, so Z3 can use the hmi constant from the module. Z3 tells the status block apart by its length (27 registers since SAFE\_TO\_LIFT was added at HR 26), because the response event doesn't carry the request's start address. A sharper version compares BAND\_A with PLC-200's raw floats on the same wire, which also catches a freeze while the tower is idle. Z2 relies on the PLC-100-to-tower polling to keep `network_time()` moving.

**Zeek Z4, ignored writes (scenario 5).** Pair each write to HR 1025 with the next read of HR 1025 from the same client and flag a mismatch. This shows a client trying to change a station that is in LOCAL.

## Open items

- [ ] v2.x: when HMIs move to the supervisory zone (172.16.0.0/24), update the HMI address in the Suricata rule 9100001 and Zeek Z1, and add the EAS controller 172.16.4.50 to Z1's allowed read-only clients.
- [ ] Vendor host behind EdgeRouter X #2: a separate device, or a VM on the presenter laptop?
- [ ] Run scenarios 2 and 3 as one continuous attack, or reset between them? Proposed: one attack, `vendor.py attack a` (scenario review S4).
- [ ] Running order: 1-2-3-4-5 with a re-stage before recovery, or 1-4-2-3-5? Proposed: 1, 4, 2+3, 5 (scenario review S4).
- [ ] How does the "Restore known-good" step show that PLC-100 runs the golden project: CLICK software project compare, or a version number held in a DS register? Proposed: `baseline.py check` for the settings (fingerprint) plus a project compare for the program (scenario review S2).
- [ ] Does the CLICK PLUS firmware in use offer a Modbus TCP IP allow-list, and how many connections does it accept at once?
- [ ] Presenter console buttons (Vendor login, Hide it, Revoke vendor, Re-stage, Reset to baseline) and the EdgeRouter X #1 vendor-rule toggle: not built yet.
- [ ] Scenario 3: keep the current attack, or the quieter one (FILL\_ENABLE\_A = 0, scenario review S5)?
- [ ] Scenario 4 with the HMI as a VM: link down from the console, or a separate HMI box?
- [ ] After the wet bench gate (M1): set the real demand inside the S3 limit and re-time every scenario.
- [ ] A camera on the towers to the projector, so the back of the room can read the jars and lamps.
