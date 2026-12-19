import { describe, expect, it } from "vitest";
import { splitAuthorName } from "./authorNames";

describe("splitAuthorName", () => {
  it("splits at the last space", () => {
    expect(splitAuthorName("Othman A. Mahmood")).toEqual({ family: "Mahmood", given: "Othman A." });
    expect(splitAuthorName("Dhiya Al-Jumeily")).toEqual({ family: "Al-Jumeily", given: "Dhiya" });
  });
  it("keeps Last, First input", () => {
    expect(splitAuthorName("Smith, Jane")).toEqual({ family: "Smith", given: "Jane" });
  });
  it("returns family only for a single token", () => {
    expect(splitAuthorName("UNESCO")).toEqual({ family: "UNESCO" });
  });
});
