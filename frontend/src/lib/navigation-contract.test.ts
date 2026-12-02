import { describe, expectTypeOf, it } from "vitest";
import type { NavigationEta, NavigationProvider } from "./navigation-contract";

describe("NavigationProvider contract", () => {
  it("NavigationEta has all required fields", () => {
    expectTypeOf<NavigationEta>().toMatchTypeOf<{
      durationSeconds: number;
      estimatedArrivalAt: string;
      provider: string;
    }>();
  });

  it("NavigationProvider.getEta returns NavigationEta promise", () => {
    expectTypeOf<NavigationProvider["getEta"]>().returns.toEqualTypeOf<Promise<NavigationEta>>();
  });
});
