// The setting the plant stands in (PLAN 4.15a, docs/look.md "The setting"): the light view, the
// default, a pale warm-grey concrete floor with pale-yellow lane markings under a pale sky-grey
// that darkens a little toward the horizon; or the dark view, the dark blue-grey of before 4.15a.
// Status colours are the same in both: they are unlit and exact (components/types.ts).
//
// Where the choice is kept: in the viewer, like the quality level (quality.ts), never in the scene
// file, since it is how a person likes to look at any plant, not part of the plant. The order:
// `?setting=` in the URL (that page only, never remembered), else the view this browser last
// chose with the HUD control, else light, for a person and for an automated browser alike.
// DOM-free apart from the Storage-shaped object passed in, so setting.test.ts runs under node.

export type Setting = "light" | "dark";

export const SETTINGS: readonly Setting[] = ["light", "dark"];

/** localStorage key for the view chosen with the HUD control. */
export const SETTING_KEY = "openfactory.setting";

export const DEFAULT_SETTING: Setting = "light";

/** The colours of each view, as sRGB hex. */
export const PALETTE = {
  light: {
    floor: 0xc8c4bd, // pale warm-grey concrete, as it renders at every level (albedo below)
    lane: 0xe4d592, // pale yellow paint, far from the alarm yellow #FACC15
    sky: 0xdde3e8, // pale sky-grey overhead
    horizon: 0xbfc6cd, // a little darker where the floor meets it
    ground: 0x8a857c, // the hemisphere light's colour from below: light bounced off the floor
  },
  dark: {
    floor: 0x18222d,
    lane: null,
    sky: 0x1f2a36, // ISA101.background, as before 4.15a
    horizon: 0x1f2a36,
    ground: 0x334155,
  },
} as const;

/**
 * The light view's surface colours (albedo) per quality level, so the floor and its paint render
 * near PALETTE.light.floor and .lane at every level (docs/look.md, "The light": at the lowest
 * level the colours are the same). Low has no environment light and no tone mapping and renders
 * a surface darker than standard and high do; measured on the software renderer, 2026-11-26:
 * the concrete at #B4AFA6 rendered #ACA79F at low and #D6D2CC at high.
 */
export const LIGHT_ALBEDO = {
  low: { floor: 0xd1cbc1, lane: 0xeee098 },
  lit: { floor: 0xa6a198, lane: 0xcdb969 },
} as const;

/** The floor's and the lanes' albedo for a setting at a quality level. */
export function albedo(setting: Setting, quality: "low" | "standard" | "high"): { floor: number; lane: number | null } {
  if (setting === "dark") return { floor: PALETTE.dark.floor, lane: null };
  return LIGHT_ALBEDO[quality === "low" ? "low" : "lit"];
}

export function isSetting(value: unknown): value is Setting {
  return typeof value === "string" && (SETTINGS as readonly string[]).includes(value);
}

/** The view a page starts in (see the header for the order). */
export function initialSetting(search: string, stored: string | null): Setting {
  const asked = new URLSearchParams(search).get("setting");
  if (isSetting(asked)) return asked;
  if (isSetting(stored)) return stored;
  return DEFAULT_SETTING;
}

/** The remembered view, or null; storage can be missing or throw. */
export function readSetting(storage: Pick<Storage, "getItem"> | null | undefined): string | null {
  try {
    return storage?.getItem(SETTING_KEY) ?? null;
  } catch {
    return null;
  }
}

/** Remember a view chosen with the HUD control; a storage failure is ignored. */
export function rememberSetting(storage: Pick<Storage, "setItem"> | null | undefined, setting: Setting): void {
  try {
    storage?.setItem(SETTING_KEY, setting);
  } catch {
    // the choice still applies to this page
  }
}

export const SETTING_TOOLTIP =
  "Setting: light (a concrete floor with lane markings under a pale sky, the default) or dark " +
  "(the dark blue-grey view). Status colours are the same in both. Your choice here is " +
  "remembered by this browser; ?setting= in the address overrides it for one page.";
