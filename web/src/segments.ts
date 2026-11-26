// Seven segments a-g of one digit (a top, b top right, c bottom right, d bottom, e bottom left,
// f top left, g middle) and the segments each character lights: the counter display's digits
// (components/devices.ts) and the code printed on a carton's label (carton.ts, PLAN 4.15b).
export const SEGMENTS: Record<string, string> = {
  "0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg", "4": "bcfg", "5": "acdfg",
  "6": "acdefg", "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g", " ": "",
};

/** Where each segment's centre lies in a digit `w` wide and `h` tall, and whether it runs across. */
export function segmentAt(name: string, w: number, h: number): { x: number; y: number; across: boolean } {
  const at: Record<string, [number, number]> = {
    a: [0, h / 2], b: [w / 2, h / 4], c: [w / 2, -h / 4], d: [0, -h / 2], e: [-w / 2, -h / 4], f: [-w / 2, h / 4], g: [0, 0],
  };
  const [x, y] = at[name];
  return { x, y, across: name === "a" || name === "d" || name === "g" };
}
