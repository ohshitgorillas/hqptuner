/**
 * @typedef {{ value: unknown, name?: string, generation: number } | null} EngineReading
 * @typedef {{ value: unknown, generation: number } | null} FileReading
 * @typedef {{ min: number, max: number, step: number } | null} Bounds
 * @typedef {{ value: string, label: string }} Choice
 * @typedef {object} FieldReading
 * @property {EngineReading} engine
 * @property {FileReading} file
 * @property {unknown} staged
 * @property {"live" | "restore" | "form" | "matrix" | "volume"} lane
 * @property {"engine" | "file"} show
 * @property {boolean} restarts
 * @property {boolean} diverges
 * @property {Bounds} bounds
 * @property {Choice[]} choices   the daemon form's own options for the setting, in the form's order; empty for a setting without a select
 * @typedef {{ drag?: unknown, staged?: unknown }} LocalValues
 * @typedef {object} FieldView
 * @property {unknown} value
 * @property {unknown} running
 * @property {string | null} name   the engine's name for the value shown, only while the value shown is the engine's own current reading
 * @property {EngineReading} engine
 * @property {FileReading} file
 * @property {unknown} staged
 * @property {boolean} dirty
 * @property {boolean} diverges
 * @property {boolean} restart
 * @property {Bounds} bounds
 * @property {boolean} unread
 * @property {FieldReading["lane"] | null} lane
 */

/**
 * A store as served while its own stamp is at or after the generation, else null.
 *
 * @template {EngineReading | FileReading} S
 * @param {S | undefined} store
 * @param {number} generation
 * @returns {S | null}
 */
const current = (store, generation) => (store && store.generation >= generation ? store : null);

/**
 * What a control shows: the held drag, else the staged edit, else the value of the store the reading names.
 *
 * @param {FieldReading | undefined} reading
 * @param {LocalValues} local
 * @returns {unknown}
 */
export const shownOf = (reading, local) => local.drag ?? local.staged ?? reading?.[reading.show]?.value ?? null;

/**
 * Whether the reading was taken at or after a generation, by the stamp of the store it shows.
 *
 * @param {FieldReading | undefined} reading
 * @param {number} generation
 * @returns {boolean}
 */
export const freshAt = (reading, generation) => current(reading?.[reading.show], generation) !== null;

/**
 * The engine's name for the value a control shows: set only when nothing held or staged overrides the value, the reading
 * shows the engine's store, and that store is stamped at or after the generation.
 *
 * @param {FieldReading | undefined} reading
 * @param {LocalValues} local
 * @param {number} generation
 * @returns {string | null}
 */
const nameOf = (reading, local, generation) =>
  reading?.show === "engine" && local.drag == null && local.staged == null
    ? (current(reading.engine, generation)?.name ?? null)
    : null;

/** @type {Pick<FieldView, "diverges" | "restart" | "bounds" | "lane">} */
const NO_MARKS = { diverges: false, restart: false, bounds: null, lane: null };

/**
 * The divergence, restart mark, bounds and lane the reading carries as served.
 *
 * @param {FieldReading | undefined} reading
 * @returns {Pick<FieldView, "diverges" | "restart" | "bounds" | "lane">}
 */
const servedMarks = (reading) =>
  reading
    ? { diverges: reading.diverges, restart: reading.restarts, bounds: reading.bounds, lane: reading.lane }
    : NO_MARKS;

/**
 * The view of one field: its reading composed with the page's own held values.
 *
 * @param {FieldReading | undefined} reading
 * @param {LocalValues} local
 * @param {number} generation
 * @returns {FieldView}
 */
export const fieldOf = (reading, local, generation) => {
  const staged = local.staged ?? reading?.staged ?? null;
  return {
    value: shownOf(reading, { drag: local.drag, staged }),
    running: shownOf(reading, {}),
    name: nameOf(reading, { drag: local.drag, staged }, generation),
    engine: reading?.engine ?? null,
    file: reading?.file ?? null,
    staged,
    dirty: staged !== null,
    ...servedMarks(reading),
    unread: false,
  };
};
