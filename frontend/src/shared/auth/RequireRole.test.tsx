import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { describe, expect, it } from "vitest";
import type { UserOut } from "../api/types";
import { AuthContext } from "./AuthContext";
import { RequireRole } from "./RequireRole";

function renderAs(user: UserOut | null, path: string) {
  const value = { user, ready: true, login: async () => user as UserOut, logout: async () => undefined };
  return render(
    <AuthContext.Provider value={value}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/" element={<p>client home</p>} />
          <Route path="/login" element={<p>login page</p>} />
          <Route path="/admin" element={<RequireRole roles={["ADMIN"]}><p>admin area</p></RequireRole>} />
          <Route path="/policies" element={<RequireRole roles={["CLIENT"]}><p>my policies</p></RequireRole>} />
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

const base: UserOut = { id: "1", email: "a@b.c", full_name: "A", phone: "1", role: "CLIENT", is_active: true, created_at: "" };

describe("RequireRole", () => {
  it("redirects anonymous users to login", () => {
    renderAs(null, "/policies");
    expect(screen.getByText("login page")).toBeInTheDocument();
  });
  it("keeps CLIENT out of the ADMIN module", () => {
    renderAs(base, "/admin");
    expect(screen.getByText("client home")).toBeInTheDocument();
  });
  it("lets ADMIN into the ADMIN module", () => {
    renderAs({ ...base, role: "ADMIN" }, "/admin");
    expect(screen.getByText("admin area")).toBeInTheDocument();
  });
  it("lets CLIENT into client pages", () => {
    renderAs(base, "/policies");
    expect(screen.getByText("my policies")).toBeInTheDocument();
  });
});
