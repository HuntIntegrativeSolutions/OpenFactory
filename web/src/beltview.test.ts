// PLAN 4.15b: where the belt view is kept, as the setting is (setting.test.ts).
import { describe, expect, it } from "vitest";
import { BELT_VIEW_KEY, initialBeltView, readBeltView, rememberBeltView } from "./beltview";

describe("the belt view (PLAN 4.15b)", () => {
  it("starts in status; the URL wins over a stored choice, and a bad value is ignored", () => {
    expect(initialBeltView("", null)).toBe("status");
    expect(initialBeltView("", "realistic")).toBe("realistic");
    expect(initialBeltView("?belts=status", "realistic")).toBe("status");
    expect(initialBeltView("?belts=realistic", null)).toBe("realistic");
    expect(initialBeltView("?belts=shiny", "nonsense")).toBe("status");
  });

  it("remembers a choice and survives storage that throws", () => {
    const store = new Map<string, string>();
    const storage = { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => void store.set(k, v) };
    rememberBeltView(storage, "realistic");
    expect(store.get(BELT_VIEW_KEY)).toBe("realistic");
    expect(readBeltView(storage)).toBe("realistic");
    const broken = { getItem: () => { throw new Error("denied"); }, setItem: () => { throw new Error("denied"); } };
    expect(readBeltView(broken)).toBeNull();
    expect(() => rememberBeltView(broken, "status")).not.toThrow();
    expect(readBeltView(null)).toBeNull();
  });
});
