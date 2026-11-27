// The Station builder's copy.
// Plain data: no imports, no behavior beyond the string choices.

/** The Station builder's titles, labels and questions. */
export const STATION_COPY = {
  title: "Station builder",
  close: "Close Station builder",
  noun: "Station",
  newLabel: "New station",
  overview: "Overview",
  name: "Name",
  remove: "Delete",
  confirm: "Confirm",
  cancel: "Cancel",
  noName: "Enter a name first", // DRAFT
  /** @param {string} n */
  overwrite: (n) => `Station "${n}" already exists. Overwrite it?`, // DRAFT
  state: {
    restarts: "Unsaved changes. Saving restarts the engine.", // DRAFT
    dirty: "Unsaved changes.", // DRAFT
    live: "Saved. Running now.", // DRAFT
    saved: "Saved.", // DRAFT
  },
  /** @param {string} n */
  deleteQuestion: (n) =>
    `Delete station "${n}"? Its snapshots, listening mode and auto-pilot record go with it. This cannot be undone.`, // DRAFT
};
