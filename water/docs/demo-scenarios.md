<!-- Markdown copy of the living doc https://claude.ai/artifact/7qxQYhgh94QBykQCRzXGaV (revision 8) as of 2026-12-05. The doc is the source of truth. Written for the single-tank v0.1 station; IPs and register map are proposals. -->

# Water Station Demo: Presenter Script & Scenario Design

Dec 5, 2026 · @Gregory

## Overview

The demo runs five scripted scenarios on one water station in about 20 minutes: normal operation, unauthorized control, a frozen display, loss of supervision, and recovery. Every attack is a script the presenter fires from a console, on an isolated network, so each run is repeatable.

**Story arc.** The audience first learns what normal looks like (tank cycling between setpoints, one HMI polling once a second). A "vendor" account then takes control and stops the pump. Next the attacker hides the damage by freezing the level on screen while the clear tank visibly drains. Then the operator screen goes dark and the station keeps running on its own. Finally the operator detects, contains, and recovers using local control.

**Station setup (from Cyber\_City.md).** Clear upper tank over a catch reservoir, 12V pump, gravity return as town demand, float switches for low, high and high-high, an ultrasonic level sensor, a local Auto/Off/Hand switch, and an alarm beacon. The water controller is a Pi running a Python Modbus TCP server. The presenter laptop is the HMI and the monitoring station, fed by a mirror port on the managed switch.

**Guesses to confirm.** Items marked *(guess)* below are my assumptions, not something the source file fixes. The biggest ones:

- *(guess)* Controller is Python + pymodbus on the Pi, not OpenPLC. The scenarios work on either; only the injection scripts change.
- *(guess)* The high-high float cuts pump power in hardware, and the low float drives the beacon directly, so the beacon still works when software lies.
- *(guess)* The "vendor" is a second device (a spare laptop or a VM on the presenter laptop) routed, not NATed, through the OpenWrt router so its own IP shows in the traffic.

### Hosts *(guess)*

| Host | IP | Role |
| --- | --- | --- |
| Water controller (Pi) | 192.168.50.10 | Modbus TCP server, port 502, unit ID 1 |
| HMI (presenter laptop) | 192.168.50.20 | Polls the controller once a second; the only allowed writer |
| Sensor (Zeek + Suricata VM) | mirror port, no IP | Watches all OT traffic |
| Vendor remote access | 10.99.0.50 | Attacker for scenarios 2 and 3, reached through a "vendor" firewall rule on the router |

### Register map *(guess, proposed)*

Modbus addresses are 0-based as sent on the wire.

| Table | Address | Name | Values |
| --- | --- | --- | --- |
| Coil | 0 | Pump command | 1 run, 0 stop (obeyed only in Remote Manual) |
| Coil | 1 | Alarm acknowledge | write 1 to acknowledge |
| Discrete input | 0 / 1 / 2 | Low / High / High-high float | 1 when wet |
| Discrete input | 3 | Local switch in Auto | 0 means Hand or Off at the panel |
| Discrete input | 4 | Pump running feedback | from relay or flow sensor |
| Input register | 0 | Tank level | 0 to 1000 (tenths of a percent) |
| Input register | 1 | Comms status | 0 OK, 1 HMI lost |
| Holding register | 0 | Mode | 0 Auto, 1 Remote Manual, 2 Off |
| Holding register | 1 / 2 | Low / High setpoint | percent, default 30 / 80 |
| Holding register | 10 | Sensor simulation ("vendor test mode") | 0 off, 1 hold the last level value |

Holding register 10 is the deliberate weakness for scenario 3. It mimics the test or simulation modes real vendors leave in field devices.

## Scenario 1: Normal operation (about 3 min)

The tank cycles between 30% and 80% on its own while one HMI reads the controller once a second; this is the baseline every later scenario breaks.

|  | Detail |
| --- | --- |
| Injection | None. Console button "Reset to baseline" restores mode Auto, setpoints 30/80, sensor simulation off. |
| Tank | Level falls with demand; pump starts near 30%, stops near 80%. Mark both setpoints on the tank with tape. |
| Screen | Level bar and trend matching the tape marks, pump ON/OFF, mode AUTO, comms OK, no alarms. |
| Modbus traffic | From 192.168.50.20 only: FC 1 (read coils), FC 2 (read discrete inputs), FC 3 (read holding), FC 4 (read input registers), once a second. No writes. |
| Detection idea | Record the baseline: one client, read functions only, about 4 requests a second. Zeek `modbus.log` and ICSNPP `modbus_detailed.log` show it. Everything later is a departure from this. |

**Presenter script**

1. "This is our town's water tower. The pump fills it, and the open valve at the bottom is the town using water."
2. Point at the tape marks. "The controller starts the pump at the low mark and stops it at the high mark. Nobody touches it."
3. Wait for one pump start. "The screen and the tank agree. Hold onto that, because it's about to stop being true."
4. Switch the laptop to the Zeek view. "Here's every message on this network. One computer, the operator screen, asking 'what's the level?' once a second. It only reads."

**Talking points**

- Industrial protocols like Modbus have no login and no encryption. Anything that can reach port 502 can read or write.
- In OT, knowing normal is most of detection: a short allowlist of who talks to whom and with which functions.
- The local Auto/Off/Hand switch and the hardware float switches are part of the design, not afterthoughts.

## Scenario 2: Unauthorized control via vendor account (about 4 min)

A script on the "vendor" host uses a stolen remote-access login to switch the station to Remote Manual and stop the pump; the tank drains and the HMI honestly shows what happened.

|  | Detail |
| --- | --- |
| Injection | Console button "Vendor login" enables the router's vendor rule (10.99.0.50 to 192.168.50.10 port 502), then runs `vendor_stop.py` on the vendor host. The script writes HR 0 = 1 (Remote Manual), then coil 0 = 0 (pump stop). *(guess: the rule is pre-staged and toggled by script, standing in for a stolen VPN or remote-desktop login)* |
| Tank | Pump stops mid-cycle. The level drops past the low tape mark and keeps falling. The low float trips the beacon. |
| Screen | Mode changes to REMOTE MANUAL, pump OFF, level falling on the trend, then LOW LEVEL alarm. The event log shows "mode changed" with no operator action. |
| Modbus traffic | New TCP session from 10.99.0.50. FC 6 write single register, address 0, value 1. FC 5 write single coil, address 0, value 0x0000. The HMI keeps polling and reads the new values. |
| Detection idea | Suricata: any Modbus write not from the HMI (rule W1 in the appendix). Zeek: a new originator to port 502 in `conn.log`, and `modbus_detailed.log` rows with func WRITE\_SINGLE\_REGISTER and WRITE\_SINGLE\_COIL from that host. |

**Presenter script**

1. "Our pump vendor has a remote login so they can help at 2 a.m. Their password was reused on another site that got breached."
2. Press "Vendor login". "I'm now the attacker, on the vendor's account."
3. Point at the pump as it stops. "Two messages. That's all it took."
4. Point at the screen. "The screen isn't lying yet. It says remote manual, pump off. If an operator is watching, they'd see it."
5. Switch to the Suricata alert. "And the network sensor sees a computer that has never written to this controller suddenly writing to it."
6. Leave the tank draining into scenario 3, or press "Reset to baseline" first. *(ask: run 2 and 3 as one continuous attack, or reset between?)*

**Talking points**

- Third-party remote access is a leading way into water systems. Ask: is it always on, shared, protected by MFA, logged?
- The attacker didn't need a vulnerability. Modbus does what any client tells it.
- Detection worked because the baseline had one writer. Where real plants have many writers, this rule gets noisy.
- Stopping a pump is visible. The next attacker step is to hide it.

## Scenario 3: Misleading display with a frozen level (about 4 min)

The attacker turns on the controller's sensor simulation mode so the reported level freezes at a normal-looking value, then stops the pump; the screen says all is well while the clear tank drains in front of the audience.

|  | Detail |
| --- | --- |
| Injection | Console button "Hide it" runs `vendor_freeze.py` from 10.99.0.50. It waits until the level is near 60%, writes HR 10 = 1 (hold last level), then HR 0 = 1 and coil 0 = 0. The controller serves the held value in IR 0 and suppresses the software low-level alarm while simulation is on. *(guess: this alarm suppression is part of the scripted "test mode"; tell me if you'd rather the attacker suppress it with a separate write)* |
| Tank | Pump off, level dropping steadily well below the low tape mark. The beacon, wired straight to the low float, still turns on. |
| Screen | Level frozen at about 60%, flat trend line, no alarms. *(guess: mode still reads AUTO because the script restores HR 0 display; or show REMOTE MANUAL as a clue the sharp-eyed can catch. Your call.)* |
| Modbus traffic | FC 6 writes to HR 10 and HR 0, FC 5 to coil 0, all from 10.99.0.50. After that, every FC 4 response carries the identical level value while the pump-running input reads 0. |
| Detection idea | Suricata: write to HR 10 from any host (rule W2). Zeek physics check: a short script that flags when the level register is unchanged for 30 polls while the pump is off and demand is on, since a real tank always moves. The beacon is the out-of-band check. |

**Presenter script**

1. "Stopping the pump got noticed. So the attacker turns on a vendor test mode that most operators don't know exists."
2. Press "Hide it". Ask the audience: "What does the screen say? What does the tank say?"
3. Let them notice the gap. "An operator in a control room 20 miles away only has the screen."
4. Point at the beacon. "This light is wired to a float switch, not to the computer. Software can't lie to it."
5. Show the Zeek notice. "The network sensor caught the write to the test-mode register, and it noticed the level hasn't moved in 30 seconds. Real water always moves."

**Talking points**

- This mirrors real ICS attacks that replayed normal values to operators while changing the process, such as Stuxnet.
- Independent alarms and physical checks (sight glass, rounds, a second sensor) catch what the screen hides.
- Hidden test, simulation and debug modes in field devices are part of the attack surface. Ask vendors what's in yours.
- Detection can check physics, not just packets: values that should change, and don't.

## Scenario 4: Loss of supervision (about 3 min)

The operator screen loses contact with the controller, and the station keeps cycling the tank on its own while a communications alarm makes the loss obvious.

|  | Detail |
| --- | --- |
| Injection | Start from baseline (Auto). The presenter physically unplugs the HMI's Ethernet cable at the switch, so the audience sees the cause. Backup: console button that blocks 192.168.50.20 on the router. *(guess: unplugging is more memorable; tell me if the laptop must stay on the OT network for the Zeek view)* |
| Tank | No change. Pump still starts at 30% and stops at 80%. |
| Screen | After 3 missed polls, a red COMMS LOST banner, values grey with "last updated" time, trend stops. The controller sets IR 1 = 1 and flashes a local comms LED. *(guess: a local LED on the panel, not the main beacon, so it isn't confused with the low-level alarm)* |
| Modbus traffic | Polls from 192.168.50.20 stop. TCP session ends (RST or idle timeout). No Modbus traffic at all until the cable goes back in, then a new session and polls resume. |
| Detection idea | Detect absence: a Zeek script that tracks the last Modbus request per HMI-to-controller pair and raises a notice after 10 s of silence (sketch Z2 in the appendix). Pair with the controller's own watchdog in IR 1. |

**Presenter script**

1. "What if the attacker, or a backhoe, cuts the link between the control room and the station?"
2. Unplug the cable and hold it up. "The operator is blind."
3. Point at the tank. "But the water tower doesn't care. The controller at the site still knows the rules."
4. Wait for a pump start or stop. "That's local control. The screen supervises; it doesn't run the plant."
5. Plug back in. "Comms restored, and the screen catches up. Now we know what we missed."

**Talking points**

- Designing for comms loss is a choice: the controller should keep a safe local mode, not freeze or shut down.
- Ask what your controller does on comms loss. *(ask: should the controller drop from Remote Manual back to Auto after a timeout? That makes scenario 4 also undo scenario 2, which is a good point but a different story.)*
- Silence is a signal. Many monitoring setups only alert on bad traffic and miss missing traffic.
- Availability matters more than confidentiality in OT, which flips the usual IT priority order.

## Scenario 5: Recovery (about 5 min)

The operator cuts off the vendor path, takes local control at the panel, restores the known-good configuration, and proves the process is healthy by checking the tank, not just the screen.

**Starting state.** Recovery needs the compromise in place. Console button "Re-stage compromise" re-runs the scenario 3 script in a few seconds after scenario 4. *(ask: or run the order 1, 4, 2, 3, 5 so the attack flows straight into recovery with no re-stage)*

|  | Detail |
| --- | --- |
| Injection | Presenter actions, not scripts, in this order. (1) Contain: console button "Revoke vendor" disables the router rule and the vendor account. (2) Local: turn the panel switch from Auto to Hand. The controller now rejects all remote writes. (3) Restore: console button "Restore known-good" writes HR 0 = 0, HR 10 = 0, setpoints 30/80 from a saved baseline, and shows a config hash that matches the golden copy. (4) Verify: watch the tank. (5) Return the panel switch to Auto. |
| Tank | In Hand the pump runs and the tank refills visibly. Beacon clears when the low float lifts. After Auto, normal cycling resumes. |
| Screen | Level jumps from the frozen 60% to the real value the moment simulation mode clears. Mode shows LOCAL HAND, then AUTO. Event log shows the revoke, the restore and the hash match. |
| Modbus traffic | The vendor script keeps retrying: the router now drops it (TCP SYNs with no reply). *(optional)* If a write did arrive while in Hand, the controller answers with Modbus exception 0x04 (server device failure) or 0x01 *(guess: pick one and keep it consistent)*. The restore writes come only from 192.168.50.20. Reads continue as in baseline. |
| Detection idea | Zeek `conn.log` shows the blocked vendor attempts (S0 state). Suricata or Zeek flag Modbus exception responses. Confirm the post-recovery traffic matches the scenario 1 baseline again: one client, reads only. |

**Presenter script**

1. "The alerts fired. Step one isn't fixing the pump, it's closing the door." Press "Revoke vendor".
2. Turn the panel switch to Hand. "Now the station only takes orders from a person standing here."
3. Point to the vendor terminal still retrying. "The attacker is still trying, and getting nothing."
4. Press "Restore known-good". "We don't trust the current settings. We load the ones we saved before the incident and check the fingerprint matches."
5. Point at the screen jump. "There's the real level. It was 60% on the screen and about 15% in the tank."
6. Watch the tank refill past the low mark, then switch back to Auto. "We trust the screen again only after the tank agrees with it."

**Talking points**

- Recovery order: contain, take local control, restore known-good, verify physically, then return to normal.
- Recovery depends on preparation: a saved configuration, a way to cut remote access fast, and staff who can run the station by hand.
- Afterwards: rotate shared passwords, require MFA and time-limited vendor access, remove or lock test modes, and keep the detections from this demo.
- Ties to EPA and CISA guidance for water systems on remote access and exposed HMIs. *(guess: you may want a slide with a specific advisory)*

## Detection appendix

These are starting sketches written against the guessed IPs and register map above; none has been run yet. Suricata's Modbus parser is usually off by default, so check that `app-layer.protocols.modbus.enabled` is `yes` in `suricata.yaml`. Keyword syntax is from the [Suricata Modbus keyword docs](https://docs.suricata.io/en/latest/rules/modbus-keyword.html); Zeek log names are from [ICSNPP-Modbus](https://packages.zeek.org/packages/view/c828dd70-9348-11eb-81e7-0a598146b5c6).

**Suricata W1, any write not from the HMI (scenario 2, 3)**

```
alert modbus !192.168.50.20 any -> 192.168.50.10 502 (msg:"WATER Modbus write from non-HMI host"; flow:to_server,established; modbus: access write; classtype:attempted-admin; sid:9100001; rev:1;)
```

**Suricata W2, write to the sensor simulation register (scenario 3)**

```
alert modbus any any -> 192.168.50.10 502 (msg:"WATER write to sensor simulation register HR10"; flow:to_server,established; modbus: access write holding, address 10; classtype:attempted-admin; sid:9100002; rev:1;)
```

**Zeek Z1, new Modbus client (scenario 2).** Alert on any `conn.log` originator to port 502 that isn't 192.168.50.20, and on `modbus_detailed.log` rows whose `func` starts with WRITE from that host.

**Zeek Z2, HMI polling stopped (scenario 4)**

```
module WaterOT;
export { redef enum Notice::Type += { HMI_Silent, Level_Frozen }; }

const hmi = 192.168.50.20;
global last_poll: time = network_time();
global alerted = F;

event modbus_message(c: connection, headers: ModbusHeaders, is_orig: bool)
    {
    if ( is_orig && c$id$orig_h == hmi ) { last_poll = network_time(); alerted = F; }
    }

event check_silence()
    {
    if ( ! alerted && network_time() - last_poll > 10 sec )
        {
        NOTICE([$note=HMI_Silent, $msg="No Modbus polls from HMI for 10s"]);
        alerted = T;
        }
    schedule 5 sec { check_silence() };
    }

event zeek_init() { schedule 5 sec { check_silence() }; }
```

**Zeek Z3, level value frozen (scenario 3)**

```
global last_level = 0;
global same_count = 0;

event modbus_read_input_registers_response(c: connection, headers: ModbusHeaders, registers: ModbusRegisters)
    {
    if ( |registers| == 0 ) return;
    if ( registers[0] == last_level ) ++same_count; else same_count = 0;
    last_level = registers[0];
    if ( same_count == 30 )
        NOTICE([$note=WaterOT::Level_Frozen, $conn=c, $msg=fmt("Tank level stuck at %d for 30 polls", last_level)]);
    }
```

Z3 assumes the HMI reads IR 0 as the first register in its FC 4 request. A sharper version also checks that the pump-running input is 0, since a full, idle tank with no demand could legitimately sit still. Z2 relies on traffic still arriving from other hosts to move `network_time()` forward; on a quiet live sensor, switch to `current_time()`.

**Zeek Z4, exception responses (scenario 5).** The base Zeek `modbus.log` has an `exception` field; alert when it is set.

## Open questions

- [ ] Controller: Python + pymodbus or OpenPLC? Everything here assumes Python.
- [ ] Hardware: the Pi + relay build from the parts list, or the ESP32 + used laptop build from the earlier plan?
- [ ] Vendor host: a separate device, or a VM on the presenter laptop?
- [ ] Run scenarios 2 and 3 as one continuous attack, or reset between them?
- [ ] Running order: 1-2-3-4-5 with a re-stage before recovery, or 1-4-2-3-5?
- [ ] On comms loss, should the controller fall back from Remote Manual to Auto?
- [ ] Audience and time slot: is about 20 minutes right, and is this for CPT 174 classmates or a general audience?
