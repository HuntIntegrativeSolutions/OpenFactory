// The burner's sentence (PLAN 5.8c, ADR-0007 decision 9): while a scene with a burner is open,
// the viewer shows it in a banner at the top of the view. A simulated burner is a heat source for
// a temperature loop, a training picture only; it models no burner management and no combustion
// safety, and the banner says so where the plant is seen. Neutral colours (ISA-101): it is a
// statement about the simulation, not an alarm.
import { cssColor } from "./isa101";

/** The sentence, word for word as the scene's description, its guide and its CONTEXT carry it. */
export const BURNER_SENTENCE = "This scene models no burner management and no combustion safety.";

/** The banner's text for a scene with these component types, or null when it has no burner. */
export function burnerBannerText(types: string[]): string | null {
  return types.includes("burner") ? BURNER_SENTENCE : null;
}

export class BurnerBanner {
  readonly element = document.createElement("div");

  constructor() {
    this.element.id = "burner-banner";
    this.element.style.cssText =
      "display:none;position:absolute;top:8px;left:50%;transform:translateX(-50%);z-index:9;" +
      "width:max-content;max-width:min(520px,calc(100vw - 32px));" +
      `font:13px Arial,sans-serif;color:${cssColor("normalText")};background:rgba(17,24,39,0.92);` +
      "border:1px solid #6b7280;border-radius:4px;padding:4px 10px;text-align:center";
  }

  /** Show or hide it for the scene now drawn. */
  update(types: string[]): void {
    const text = burnerBannerText(types);
    this.element.textContent = text ?? "";
    this.element.style.display = text ? "block" : "none";
  }
}
