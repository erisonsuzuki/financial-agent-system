import { afterEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { POST as login } from "../app/api/auth/login/route";
import { POST as consume } from "../app/api/auth/magic-link/consume/route";

function post(path: string) {
  return new NextRequest("http://localhost" + path, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

describe("web authentication credentials", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("keeps the access token in the HttpOnly cookie, not the response body", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ access_token: "test-token" })));
    const response = await login(post("/api/auth/login"));
    expect(await response.json()).toEqual({ ok: true });
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(response.headers.get("set-cookie")).toMatch(/fas_token=test-token;.*HttpOnly/);
  });

  it("keeps the setup token in the HttpOnly cookie, not the response body", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({
      requires_password_setup: true,
      setup_token: "test-setup-token",
    })));
    const response = await consume(post("/api/auth/magic-link/consume"));
    expect(await response.json()).toEqual({ requires_password_setup: true });
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(response.headers.get("set-cookie")).toMatch(/fas_setup_token=test-setup-token;.*HttpOnly/);
  });
});
