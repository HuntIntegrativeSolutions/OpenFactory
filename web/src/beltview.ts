// The belt view (PLAN 4.15b, docs/look.md "Two views: status and realistic"; ruled 2026-11-24):
// `status`, the default, draws a running belt's whole surface in status green and a stopped one in
// status grey, as before; `realistic` draws a belt as dark rubber and shows its status on an
// indicator lamp at the drive end and on its label plate, in the same exact status colours. Every
// other status surface is the same in both.
//
// Where the choice is kept: as the setting is (setting.ts), in the viewer and never in the scene
// file. `?belts=` in the URL for that page only, else the view this browser last chose with the
// HUD control, else status. DOM-free apart from the Storage-shaped object passed in.

export type BeltView = "status" | "realistic";

export const BELT_VIEWS: readonly BeltView[] = ["status", "realistic"];

/** localStorage key for the view chosen with the HUD control. */
export const BELT_VIEW_KEY = "openfactory.belts";

export const DEFAULT_BELT_VIEW: BeltView = "status";

export function isBeltView(value: unknown): value is BeltView {
  return typeof value === "string" && (BELT_VIEWS as readonly string[]).includes(value);
}

/** The belt view a page starts in (see the header for the order). */
export function initialBeltView(search: string, stored: string | null): BeltView {
  const asked = new URLSearchParams(search).get("belts");
  if (isBeltView(asked)) return asked;
  if (isBeltView(stored)) return stored;
  return DEFAULT_BELT_VIEW;
}

/** The remembered belt view, or null; storage can be missing or throw. */
export function readBeltView(storage: Pick<Storage, "getItem"> | null | undefined): string | null {
  try {
    return storage?.getItem(BELT_VIEW_KEY) ?? null;
  } catch {
    return null;
  }
}

/** Remember a belt view chosen with the HUD control; a storage failure is ignored. */
export function rememberBeltView(storage: Pick<Storage, "setItem"> | null | undefined, view: BeltView): void {
  try {
    storage?.setItem(BELT_VIEW_KEY, view);
  } catch {
    // the choice still applies to this page
  }
}

export const BELT_VIEW_TOOLTIP =
  "Belts: status (a running belt is green, a stopped one grey, the default) or realistic (dark " +
  "rubber, with each belt's status on a lamp at its drive and on its label). Every other status " +
  "colour is the same in both. Your choice here is remembered by this browser; ?belts= in the " +
  "address overrides it for one page.";
