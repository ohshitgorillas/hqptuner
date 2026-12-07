# Roadmap: HQPTuner v1

## Overview

The open cycle fixes the login problems Small Green Computer reported on its sonicTransporter and Sonicorbiter units running 1.20.2. Those units run HQPTuner from source under systemd with no Docker, pin `HQPTUNER_HQP_HOST=127.0.0.1`, and from their 3.1.103 release no longer pin the username or password; the filesystem is read-only except `/persistent/sgc/hqptuner`. The saved-password fix comes first because dropping the pinned pair leaves every owner with a non-default password logging in again after each restart until it lands.

Phases 4 to 7 bring HQPTuner up to HQPlayer Embedded 6.3.0, verified against its changelog, readme and manual and the running 6.3.0 engine. The HF filter phase comes first because 6.3.0 renamed `20k`, which breaks the HF filter advice today; the other three add what 6.3.0 introduced.

## Phases

- [x] **Phase 1: Saved password survives a restart** - A login with save password ticked keeps its password across an HQPTuner restart, even on an install with no connection record yet
- [x] **Phase 2: Pinned host login** - A login on an install whose environment pins the host is not refused because the login screen holds another spelling of that address
- [x] **Phase 3: One state folder setting** - One setting names a writable folder under which every store and the login key default, so an appliance points HQPTuner at one place
- [ ] **Phase 4: HF filters from HQPlayer 6.3** - The HF filter advice and choices work with the HQPlayer 6.3.0 filter list, where 20k became 20k lp and 18k lp, 18k mp and 20k mp are new, each shown in words
- [ ] **Phase 5: EQ sections keep their phase choice** - A parametric EQ section carrying the HQPlayer 6.3 p=l or p=m argument keeps it through HQPTuner, and the stage editor raises no issue for it
- [ ] **Phase 6: IIR to FIR ringing limit survives** - The HQPlayer 6.3 matrix setting for the maximum pre-ringing time of IIR to FIR conversion survives every HQPTuner write that touches the matrix
- [ ] **Phase 7: Skip cleanup filter for DSD sources** - HQPTuner reads and sets the HQPlayer 6.3 engine setting that keeps the HF cleanup filter off DSD sources when output is SDM

## Phase Details

### Phase 1: Saved password survives a restart

**Goal:** A user who logs in with "save password" ticked stays logged in, and HQPTuner keeps talking to HQPlayer, after HQPTuner restarts.

**Evidence:** On an install with no connection record, a login with `remember` true and a non-default password writes `connection.json` with `remember: false` and an empty password. `remembered()` (`hqptuner/api/routes/connection.py:157`) reads the absent record as no, the login applies the record with that value, and `stored_form` (`hqptuner/core/connection.py`) writes no password. After a restart HQPTuner has no password and the login cookie, bound to the pair in force, no longer verifies. Reported by Small Green Computer against 1.20.2.

**Success criteria:**
1. After a "save password" login with a non-default password on an install with no connection record, an HQPTuner restart leaves the browser logged in and HQPTuner connected to HQPlayer.
2. After a "log in every time" login, a restart stores no password, as today.
3. `docs/architecture.md` states the new rule in place of "`remember` on a login decides that browser's cookie alone and never the stored connection record" (`docs/architecture.md:47`).

**Owner decisions before planning:** the changelog line, verbatim.

### Phase 2: Pinned host login

**Goal:** On an install whose environment pins the host, logging in is not refused because the login screen holds another spelling of that address.

**Evidence:** Small Green Computer units pin `HQPTUNER_HQP_HOST=127.0.0.1`. The login screen seeds the host field from the host in force, then a single discovery answer overwrites it with the box's LAN address (`hqptuner/static/store/setup.js:137`, `:247`), and a user may type that address too. `pinned_mismatch` (`hqptuner/core/connection.py`) compares strings, so the login is refused with `login_values_pinned` before HQPlayer is asked. Clearing the host field works around it.

**Success criteria:**
1. On an install pinning the host, a user who opens the login screen and enters only the username and password is logged in.
2. On such an install, the login screen never offers or sends an address other than the pinned one as the host.
3. On an install pinning nothing, discovery and a typed host behave as today.

**Owner decisions before planning:** the fix shape (the pinned host shown read-only and not sent, or the login using the pinned host whatever was typed); any new or changed login-screen wording, verbatim; the changelog line, verbatim.

### Phase 3: One state folder setting

**Goal:** An appliance or packager points HQPTuner at one writable folder and every file HQPTuner writes lands there.

**Evidence:** Outside a frozen build every store defaults to `state/` beside the package (`hqptuner/config.py` `_store`), which is read-only on Small Green Computer units, and `login-secret.key` sits beside the connection file. They had to set one variable per store and missed `HQPTUNER_CONNECTION_FILE` and `HQPTUNER_AUTOPILOT_FILE`, so a "save password" login answered 500 `store_unwritable`. `HQPTUNER_DATA_DIR` already exists and names the bundled static JSON, not a writable folder.

**Success criteria:**
1. With only the new setting set, every store in `Config.STORES` and `login-secret.key` default under that folder.
2. A per-store variable that is set still wins over the folder.
3. With the new setting unset, every store defaults where it does today.
4. `README.md`'s configuration table documents the setting.

**Owner decisions before planning:** the setting's name; the changelog line, verbatim.

**Out of scope for phases 1 to 3:** the Docker-free pinned-value wording (86a9d9f4) and the connection panel's address guidance (3b776c26, 5541e580), already on `dev`.

### Phase 4: HF filters from HQPlayer 6.3

**Goal:** On HQPlayer 6.3.0 the HF filter advice and the HF filter choices work with the engine's new filter list, and each new filter shows in words.

**Evidence:** The hqplayerd 6.3.0-8 changelog: "Add new 18k cleanup filter and mp-option for both 18k and 20k". The running 6.3.0 engine on Opal lists `none` (0), `18k lp` (8), `18k mp` (9), `20k lp` (1), `20k mp` (10), `30k` (2), `40k` (3), `50k` (4), `2x` (5), `4x` (6), `8x` (7); 6.2 listed `20k` at value 1 and no 18k filter. Manual §8, p. 54, describes all four. HQPTuner keys on the name `20k`: `CORNER_KHZ` (`hqptuner/engine/junkcurve.py:34`) has no `18k` or `20k lp`; the 20k verdict (`hqptuner/engine/junkadvisor.py:240`) names `filter="20k"`, which 6.3 no longer lists; and `treated()` (`junkadvisor.py:211`) reads `20k lp` and the 18k filters as unknown, so it takes any of them as already treating the signature. The HF filter select (`hqptuner/static/store/schema/output.js:166`) shows the engine's tokens as they come. `hqptuner/data/engine-enums.json` still holds the 6.2 list.

**Success criteria:**
1. On HQPlayer 6.3.0, the 20k advice names a filter the engine lists, and applying it engages that filter.
2. With `18k lp`, `18k mp`, `20k lp` or `20k mp` engaged, the advice judges it by its corner, as it judges `30k`, `40k` and `50k`.
3. The HF filter choices show `18k lp` as "18k linear phase", `18k mp` as "18k minimum phase", `20k lp` as "20k linear phase" and `20k mp` as "20k minimum phase".
4. On HQPlayer 6.2, which lists `20k`, the advice and the choices behave as today.

**Owner copy:** "18k linear phase" and "20k minimum phase" (owner, 2026-12-06); "18k minimum phase" and "20k linear phase" follow the same pattern.

**Owner decisions before planning:** whether the 20k advice recommends the linear-phase or the minimum-phase 20k filter; the changelog line, verbatim.

### Phase 5: EQ sections keep their phase choice

**Goal:** A parametric EQ section carrying HQPlayer 6.3's per-section phase argument keeps it through HQPTuner.

**Evidence:** Manual §7.3, p. 50: "each parametric IIR plugin section can contain “p” argument with value “l” (linear phase) or “m” (minimum phase)", deciding whether IIR to FIR may convert that section to linear phase. In the vendored eqlab `hqptuner/static/vendor/eqlab/core/matrixspec.js`, `iirArgIssues` (`:182`) reports `"p" does not apply to peak`, and `editedStage` (`:265`) rebuilds an edited stage from a fixed argument order without `p`, so editing any argument of such a section drops its `p`. A section left unedited keeps its raw text and survives.

**Success criteria:**
1. A section with `p=l` or `p=m` shows no issue in the stage editor.
2. Editing another argument of such a section keeps its `p` as it was.
3. Sections without `p` behave as today.

**Owner decisions before planning:** whether the stage editor offers `p` as a control, and its wording, verbatim; whether the fix lands in eqlab upstream or the vendored copy; the changelog line, verbatim.

### Phase 6: IIR to FIR ringing limit survives

**Goal:** The HQPlayer 6.3 matrix setting for the maximum pre-ringing time of IIR to FIR conversion is never lost to an HQPTuner write.

**Evidence:** The hqplayerd 6.3.0-8 changelog: "Add option to specify maximum allowed pre-ringing length for IIR to FIR". Manual §7, p. 46: linear-phase conversion can be limited "by specifying maximum allowed amount of pre-ringing in time (negative value disables this)", and "The ringing time setting overrides possible value set in the parametric sections". The readme's `<matrix>` element (§1.11) does not document its attribute; `iir2fir` still lists only 0, 1 and 2. Unknown before planning: the attribute's name in the config, and whether HQPTuner's matrix writes keep an attribute HQPTuner does not know.

**Success criteria:**
1. A ringing time set in HQPlayer is still set after every HQPTuner write that touches `<matrix>`.
2. On HQPlayer 6.2, matrix writes behave as today.

**Owner decisions before planning:** whether HQPTuner shows the setting or only carries it; its wording, verbatim, if shown; the changelog line, verbatim.

### Phase 7: Skip cleanup filter for DSD sources

**Goal:** HQPTuner reads and sets `<engine sdm_nocleanup>`, which keeps the HF cleanup filter off DSD sources when output is SDM.

**Evidence:** hqplayerd 6.3.0 readme line 221: "Skip source cleanup filter for DSD sources", `0` processes source cleanup also for DSD sources, `1` skips it. Manual §4.5, p. 27, "Skip cleanup filter": "source cleanup filters are not applied to DSD sources, when output mode is SDM. This allows leaving the desired cleanup filter enabled at all times, and having it only applied to PCM sources", and it "saves considerable amount of processing power". The cleanup filters are the HF filters of phase 4 (the 6.3.0 changelog calls the new 18k one a "cleanup filter"). HQPTuner does not mention `sdm_nocleanup` yet.

**Success criteria:**
1. The setting shows its value from HQPlayer, and a change reaches HQPlayer.
2. Presets carry it.
3. Against HQPlayer 6.2, which has no such attribute, HQPTuner writes none.

**Owner decisions before planning:** where the setting shows; its label and any hint, verbatim; the changelog line, verbatim.
