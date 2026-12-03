# Roadmap: HQPTuner v1

## Overview

The open cycle fixes the login problems Small Green Computer reported on its sonicTransporter and Sonicorbiter units running 1.20.2. Those units run HQPTuner from source under systemd with no Docker, pin `HQPTUNER_HQP_HOST=127.0.0.1`, and from their 3.1.103 release no longer pin the username or password; the filesystem is read-only except `/persistent/sgc/hqptuner`. The saved-password fix comes first because dropping the pinned pair leaves every owner with a non-default password logging in again after each restart until it lands.

## Phases

- [ ] **Phase 1: Saved password survives a restart** - A login with save password ticked keeps its password across an HQPTuner restart, even on an install with no connection record yet
- [ ] **Phase 2: Pinned host login** - A login on an install whose environment pins the host is not refused because the login screen holds another spelling of that address
- [ ] **Phase 3: One state folder setting** - One setting names a writable folder under which every store and the login key default, so an appliance points HQPTuner at one place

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

**Out of scope for all three phases:** the Docker-free pinned-value wording (86a9d9f4) and the connection panel's address guidance (3b776c26, 5541e580), already on `dev`.
