import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppRoutes } from "@/App";
import { ExecutionPlanTree } from "@/components/analyzer/ExecutionPlanTree";
import { AuthProvider } from "@/context/AuthContext";
import { LoginPage } from "@/pages/AuthPages";
import { ConnectionsPage } from "@/pages/ConnectionsPage";
import type { PlanNode } from "@/types/api";

vi.mock("@/services/endpoints", async () => {
  const actual = await vi.importActual<typeof import("@/services/endpoints")>(
    "@/services/endpoints"
  );
  return {
    ...actual,
    authApi: {
      ...actual.authApi,
      me: vi.fn().mockRejectedValue(new Error("unauthenticated")),
    },
  };
});

describe("QueryLens Frontend", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("validates login form inputs before submitting", async () => {
    const qc = new QueryClient();
    const user = userEvent.setup();

    render(
      <QueryClientProvider client={qc}>
        <AuthProvider>
          <MemoryRouter>
            <LoginPage />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>
    );

    const submit = await screen.findByRole("button", { name: /sign in/i });
    await user.click(submit);

    expect(await screen.findByText(/enter a valid email address/i)).toBeInTheDocument();
    expect(await screen.findByText(/password is required/i)).toBeInTheDocument();
  });

  it("redirects unauthenticated users away from protected routes", async () => {
    const qc = new QueryClient();

    render(
      <QueryClientProvider client={qc}>
        <AuthProvider>
          <MemoryRouter initialEntries={["/dashboard"]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>
    );

    expect(await screen.findByText(/sign in to querylens/i)).toBeInTheDocument();
  });

  it("validates database connection creation form", async () => {
    const qc = new QueryClient();
    const user = userEvent.setup();

    render(
      <QueryClientProvider client={qc}>
        <AuthProvider>
          <MemoryRouter>
            <ConnectionsPage />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>
    );

    await user.click(screen.getByRole("button", { name: /connect database/i }));
    await user.click(screen.getByRole("button", { name: /save connection/i }));

    expect(await screen.findByText(/connection name is required/i)).toBeInTheDocument();
    expect(await screen.findByText(/host is required/i)).toBeInTheDocument();
    expect(await screen.findByText(/database name is required/i)).toBeInTheDocument();
  });

  it("renders interactive execution plan tree nodes and inspector details", async () => {
    const user = userEvent.setup();
    const rootNode: PlanNode = {
      node_id: "node-1",
      node_type: "Sort",
      relation_name: null,
      alias: null,
      index_name: null,
      join_type: null,
      startup_cost: 120.5,
      total_cost: 145.2,
      plan_rows: 500,
      plan_width: 48,
      actual_startup_time_ms: null,
      actual_total_time_ms: null,
      actual_rows: null,
      actual_loops: null,
      shared_hit_blocks: null,
      shared_read_blocks: null,
      filter_condition: null,
      index_cond: null,
      sort_key: ["created_at DESC"],
      is_expensive: false,
      warnings: [],
      children: [
        {
          node_id: "node-2",
          node_type: "Seq Scan",
          relation_name: "orders",
          alias: "orders",
          index_name: null,
          join_type: null,
          startup_cost: 0,
          total_cost: 95,
          plan_rows: 2500,
          plan_width: 48,
          actual_startup_time_ms: null,
          actual_total_time_ms: null,
          actual_rows: null,
          actual_loops: null,
          shared_hit_blocks: null,
          shared_read_blocks: null,
          filter_condition: "(customer_id = 105)",
          index_cond: null,
          sort_key: null,
          is_expensive: true,
          warnings: ["Sequential scan on ~2,500 estimated rows"],
          children: [],
        },
      ],
    };

    render(<ExecutionPlanTree rootNode={rootNode} />);

    expect(screen.getByText("Execution Plan Tree")).toBeInTheDocument();
    expect(screen.getByText("on orders")).toBeInTheDocument();

    await user.click(screen.getByText("on orders"));
    expect(screen.getByText("(customer_id = 105)")).toBeInTheDocument();
  });
});
