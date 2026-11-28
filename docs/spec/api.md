# REST API contract

This document owns the contract HQPTuner's REST API keeps with its clients.

## Field readings

`GET /api/config` returns the shared field reading directly, without a `data` wrapper:

```js
{
  generation,
  fields: { [key]: FieldReading },
  unread: [{ name, reason }]
}
```

Each setting's `FieldReading` has these members:

```js
{
  engine: { value, name, generation } | null,
  file: { value, generation } | null,
  staged: value | null,
  lane: "live" | "restore" | "form" | "matrix" | "volume",
  show: "engine" | "file",
  restarts: boolean,
  diverges: boolean,
  bounds: { min, max, step } | null,
  choices: [{ value, label }]
}
```

`engine.value` is the Engine's list index for an enumeration, with its Engine name in `name`; `engine` is null when the field is off chain or its Engine source has not been read; an off chain field shows its `file` value. `file.value` retains the enum ID or the form's own domain, and `file` is null before that source has been read. Each store's `generation` records its acquisition generation; the response's `generation` is the lifecycle generation. The server does not assign a new acquisition stamp merely by serving a retained value.

`staged` is the pending buffer's value, or null when its destination store already holds that value. Reconciliation compares values in the destination store's domain. The latest change to a live setting applies immediately. Restart-class changes remain staged until Apply; a newer staged value replaces the older one, and Apply restarts the engine once.

`lane` names the field's write lane and `show` names the store used for display; off chain it is `file`, written by `restore`. `restarts` describes the field's own restart classification, independently of other edits in a staged batch. A restart mark never appears merely because another staged field needs a restart. `diverges` reports whether the Engine and File disagree, compared by the server in one domain; an Engine list index is never compared directly with a File enum ID. It is false when either store is unread, off chain or otherwise incomparable. Clients keep no lane table, compare no Engine indices with File enum IDs and derive no per-field restart or divergence policy.

An off chain field is one the Engine has a chain loaded for and that belongs to the other chain: PCM's filters and dither while SDM is loaded, SDM's filters and modulator while PCM is loaded. While the Engine's chain is unknown, because State and Status are not read or not from the current generation, no field is off chain.

An off chain field shows its File value, the one the daemon's form holds for it, with its full `choices`: `show` is `file`, `lane` is `restore` and `restarts` is true. The Engine has no list index for it and no setter reaches it, so a pick stages in the File domain and Apply writes it through the restore lane. A field on the loaded chain keeps `show` as registered, and a field whose Engine source has not been read yet keeps it too.

`bounds` comes from the daemon's form or `VolumeRange`. A limit the form gives always wins. Where the form gives none, the register states a step for the whole-number settings (1), the decibel settings (0.1) and the live volume (0.5, since `VolumeRange` reports no step), and a min and max with the form's step for the two loudness steepness settings. A numeric setting with neither is not served; it is named in `unread`. Numeric controls wait until the daemon has reported their limits. Last-known limits and invented limits are not substitutes for that evidence.

`choices` is the list of options the daemon's `/config` form gives for the setting's select, each as the form's own `value` and its `label`, in the form's order. Values stay in the form's domain and are never translated to an Engine index. A setting whose form carries no select has an empty list. The list follows the same retained form evidence as `file`, so it does not empty while a refresh is under way. The `/matrix` form's lists are served by `/api/matrix`, not here.

`unread` names, apart from `fields`, each registered setting the response leaves out of `fields`, with a `reason`. A served field always means read. The reasons are `source_not_current` (the setting's limits source has not been read, or is not from the current generation), `limits_incomplete` (the source was read but gives no complete limits) and `no_source` (no daemon source for its limits is known; block count and the CUDA devices, which are read on `/api/engine`). A backend's settings are named only while the config form's `backend` select lists that backend, and are never named before any config form is read. A backend that select does not list has its settings neither served nor named.

After a restart the backend re-reads File sources in the background. The page keeps showing the last known values until the fresh reading arrives, then replaces them; controls never show "unread" during this refresh. An older acquisition stamp still identifies the older acquisition, but does not by itself clear the displayed value. An accepted File write re-reads the affected sources. The refresh requirement is not satisfied by retaining old values without re-reading them.

The registered read-only fields are `profiles`, `active_preset`, `device_caps`, `info`, `release`, `license` and `app_version`. Each is served in `fields` as `{ value, readonly: true }`. `profiles.value` preserves the preset listing's `{ value, options }` payload, and `active_preset.value` identifies the active HQPTuner preset. The other values carry device capabilities, daemon info, release, license and app version respectively. Their existing displays remain available through this same config reading; they have no separate metadata feed.

## Health

`GET /api/health` returns this object directly:

```js
{
  phase: "Down" | "Reachable" | "Ready" | "Alarm",
  generation,
  connected_at,
  credentials_ok: true | false | null,
  address_found: true | false | null
}
```

`phase` and `generation` belong to the lifecycle. `connected_at` is elapsed seconds since the standing connection became Reachable, or null without a connection; it is not a timestamp. `credentials_ok` reports learned credential acceptance or rejection, and is null without conclusive evidence. Credential rejection does not change the lifecycle phase.

`address_found` is false for name resolution failure or host/network unreachable, true after a successful TCP connection or an explicit connection refusal, and null before the first dial or after an inconclusive dial timeout. An authentication or application-handshake failure does not erase evidence that the host was found. Address and credential evidence reset when their target or credentials change. Health serialization performs no dial or independent phase inference.

## Pipeline staging

The client stages pipeline rows only. The server's pending buffer derives their count and owns rows and count as one edit. At 128 rows the page stops offering the add button; there is no refusal message. At the minimum it does not offer the remove button.

## Deleting a station

`DELETE /api/preset/{name}` deletes a station and every record kept under its name (`docs/spec/state.md` "Preset operations"), and answers 200 with `{"deleted": <name>}`. It is never refused for the station being the loaded one: the active pointer clears and the engine keeps running what it runs. It sends no restore, and sets no idle gate. The refusals are `not_found` (no station holds the name), `name_invalid`, `daemon_read_failed` (the daemon's settings archive could not be read, or its delete failed), `daemon_write_failed` (the daemon still lists the mirror after its delete) and `store_unwritable`. A refusal from the daemon's mirror leaves every local record in place.

## Saving a station

`PUT /api/preset/{name}` saves a station from the Station builder (`docs/spec/state.md` "Preset operations"). It sets no idle gate.

The body is `{"source": <name>, "answers": {<config field>: <value>}, "hardware": {<engine attribute>: <value>}}`.

- `source` names the saved station the builder started from, and is empty for a New station.
- `answers` are config fields written over the base.
- `hardware` is the `<engine>` overrides (`cuda`, `multicore`, `ecores`, `nblocks`, `cuda_dev`, `cuda_cdev`), left out when the Hardware step was not answered.

It answers 200 with `{"name": <name the station is kept under>, "restarted": <whether the engine restarted>}`.

The refusals are `name_invalid` (a name the store refuses), `not_found` (a `source` the store does not hold), `invalid_input` (an answer that is not a config field, or an override that is not an `<engine>` attribute or is outside its domain), `daemon_read_failed` (the daemon's settings could not be read, or its restore failed), `daemon_write_failed` and `store_unwritable`. A refusal before the write changes nothing; a daemon failure during the restart leaves the station saved.

## Station builder checks

Five `POST` routes run the Station builder's checks on the daemon. They are `POST`, never `GET`: each rescans or restarts the daemon. None is refused and none waits for idle: each runs when called, whether or not something is playing, and sets no idle gate. Two checks called together run one after the other. A check never writes a station; its answer is the builder's to write into its own copy.

- `POST /api/station/checks/refresh-devices` (no body) rescans the daemon's devices and answers `{"answer": [{"value", "label"}], "restored": <report>}`: the network listings the daemon then offers, in its order, an empty list being an answer. The rescan stops the engine, so the live settings it dropped are put back and `restored` is the live apply's readback report, or `null` when the engine's chain is unknown and there was nothing to put back. It costs a rescan.
- `POST /api/station/checks/ipv6` with `{"naa": <listing>}` restarts the daemon on the network backend with IPv6 on and answers `{"answer": <bool>, "readback": {"restored": <bool>, "unrestored": [<field>]}}`. `answer` is true when the NAA stays listed, so the builder writes IPv6 on. The daemon is restored to the config it had and read back: `readback` names any field that does not read its before-value again. It costs two restarts.
- `POST /api/station/checks/usb-listings` with `{"backend": <backend>, "first": <listing>, "second": <listing>}` rescans the daemon's devices and answers `{"answer": <verdict>, "restored": <report>}`, `restored` as for refresh-devices. The verdict is `{"device": <listing>}`, the one of the two that went, or `{"reason": <text>}` when both are gone or neither is. It costs a rescan.
- `POST /api/station/checks/connection` with `{"backend": <backend>, "device": <device>}` restarts the daemon on that backend and device (for the network backend, `<endpoint>/<device>` as the config form names it) and answers `{"answer": <limits or null>, "readback": {"restored": <bool>, "unrestored": [<field>]}}`. `answer` is `{"device", "pcm_rates", "dsd_rates"}`, the limits that device announces in the log hqplayerd writes when it connects to it, or `null` when the log holds no announcement for that device. The daemon is restored to the backend and device it had and read back, as for ipv6. It costs two restarts.
- `POST /api/station/checks/dsd48` takes the same body and runs the same restart and the same read of the device's own announcement. `answer` is `"yes"` when a DSD rate it announces is a whole multiple of 48 kHz times 64, `"no"` when it announces none, and `"nothing"` when it announced nothing; `readback` is as for connection. It costs two restarts.

The refusals are `invalid_input` (a backend that has no device listings, and for the two device checks a backend or device they cannot write) and `daemon_read_failed`.

## Errors

Every refusal the REST API sends is `{"detail": ..., "code": ...}`. `detail` is FastAPI's field, a sentence or the live lane's per-field reasons dict, user-facing and reworded at will; nothing branches on it and no test asserts it (`docs/spec/testing.md` rule 9). `code` is the stable identifier a client acts on. The status is a property of the code, so a route names the cause and never picks a status.

| code | status | meaning |
|---|---|---|
| `no_credentials` | 503 | app built without hqplayerd management credentials |
| `credentials_refused` | 503 | a credential the app holds that hqplayerd refused |
| `no_http_client` | 503 | app built without HTTP management credentials for the 8088 config lane |
| `backup_failed` | 500 | the settings backup taken before a destructive restore could not be written |
| `not_loaded` | 503 | first poll of the daemon has not landed yet |
| `daemon_read_failed` | 502 | a read from hqplayerd's HTTP or 4321 interface failed |
| `daemon_log_absent` | 404 | hqplayerd answered its log page 404: it has no log to serve |
| `daemon_write_failed` | 502 | a write to hqplayerd failed |
| `daemon_unavailable` | 503 | 4321 not connected, timed out, or answered unparseably |
| `daemon_refused` | 503 | daemon answered `result="Error"` |
| `not_found` | 404 | no preset, profile or library under that name |
| `name_invalid` | 422 | a preset name the shared name rule rejects |
| `invalid_input` | 422 | a value a store or the config editor rejects |
| `nothing_staged` | 400 | apply with nothing to apply |
| `fields_unknown` | 422 | a field no lane accepts |
| `values_unknown` | 422 | `PUT /api/livepresets/{name}` body `values` names a value that is not an enumerated id of the record's chain, a value for a field not named in `fields`, a mode other than `pcm` or `sdm`, or a flag outside 0/1, or a matrix profile the daemon does not list |
| `stations_unknown` | 422 | a live snapshot save naming a station the preset store does not hold |
| `store_too_new` | 409 | a JSON store stamped by a newer HQPTuner |
| `state_unreadable` | 422 | a state upload that is not a state archive this build can read, or is past `HQPTUNER_STATE_MAX_BYTES` |
| `state_too_new` | 409 | a state upload carrying a store stamped by a newer HQPTuner |
| `store_corrupt` | 500 | a store file that exists but does not read as a JSON object |
| `store_unwritable` | 500 | a store read, write or delete the filesystem refused |
| `archive_unreadable` | 500 | an uploaded backup archive that is not a readable zip, or whose descriptions will not parse |
| `chain_unknown` | 409 | engine's active chain unknown, no live state to snapshot |
| `route_refused` | 409 | live lane refused the batch; `detail` names each field's reason |
| `route_unknown` | 404 | no route at that path |
| `method_not_allowed` | 405 | a real path, wrong method |
| `internal_error` | 500 | an exception no other handler maps; its traceback is in the log |

## Lane reports in a 200 body

Lane reports returned inside a 200 body carry the same vocabulary per item: a failed setter is `{"ok": false, "error": ..., "code": ...}`, its `code` the raised error's own (`daemon_unavailable`, `daemon_refused`, `invalid_input`). A preset save that fails is a refusal like load and delete, the save an apply asks for included. A live report also says whether playback stopped under the batch (`playback_stopped`), and a client reports that as a failed apply.

## Connection

Neither credential field is empty by default, since both fall back to hqplayerd's published stock pair, so a field's emptiness does not say whether the install has been configured; a password that is not the stock default does. `GET /api/connection` reports it as `has_password`, so the connection panel can tell a stored credential from a defaulted one. A blank password field in that panel keeps whichever credential is in force and never clears one.

## Meter feed

The meters read the daemon's metering stream (`docs/spec/protocol.md` "Metering side channel") from `GET /api/meter/feed` as server-sent events, each an `event:` line naming it and a `data:` line of compact JSON. Two events are sent:

- `geometry`, sent ahead of the first `frame` it describes and again on every change: `nyquist` (float, Hz, the header's `bandwidth`), `channels` (int), `bins` (int, the header's `xformLength`), `rate` (int, Hz, the metering rate `(xformLength − 1) / transformTime` rounded to whole hertz). The metering rate is set by the daemon from the playback path, not the source rate.
- `frame`, one finished stride: `channels` (a list, one entry per channel: `peak` float dBFS max-held over the stride, `rms` float dBFS power-averaged over the stride, `bins` a base64 string of two bytes a bin, low byte first, each a count of 0.5 dB steps below full scale), `at` (int, samples at the geometry's `rate`, the sample the stride starts at, counted from the feed's reset) and `n` (int, samples at that rate, the samples the stride covers).

A consumer tests every `frame` in whole samples: one whose `at` is not the previous `frame`'s `at + n` is a break. A `frame` dropped from a full subscriber queue and a partial stride dropped at a geometry change each show up as one. Frames that arrive while no page is attached are not counted, so a reconnect carries no gap in its stamps and is a break by being a new connection.

## Volume

Beyond the persistent volume settings (`docs/spec/settings-classification.md` "Volume"), the running engine's current volume is real-time control on its own lane: `Volume` (4321) writes immediately, `VolumeRange` reports the live bounds and the `enabled` flag, and `State.volume` is the current level. HQPTuner exposes this as `GET/POST /api/volume` — a dedicated immediate-write path, never staged, never restarting. It is usable only when `VolumeRange enabled=1` (volume control active — not fixed volume, and an active stream); the UI grays the slider otherwise.
