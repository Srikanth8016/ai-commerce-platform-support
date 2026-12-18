export interface PlannedAgentDefinition {
  id: string;
  name: string;
  agentType: string;
  status: "planned";
  description: string;
  plannedCapabilities: string[];
}

export const PLANNED_AGENTS: PlannedAgentDefinition[] = [
  {
    id: "shopping-agent",
    name: "Shopping Agent",
    agentType: "Discovery & Recommendations",
    status: "planned",
    description:
      "Natural-language product search, catalog comparison, and personalized recommendations.",
    plannedCapabilities: ["Catalog Search", "Product Comparison", "Cart Assistance"],
  },
  {
    id: "order-agent",
    name: "Order Agent",
    agentType: "Order & Fulfilment Support",
    status: "planned",
    description:
      "Authenticated order status lookup, shipment tracking explanations, and delivery updates.",
    plannedCapabilities: ["Order Lookup", "Shipment Tracking", "Cancellation Guidance"],
  },
  {
    id: "support-agent",
    name: "Support Agent",
    agentType: "Customer Support Triage",
    status: "planned",
    description:
      "General policy Q&A, issue triage, and escalation handoff to human support supervisors.",
    plannedCapabilities: ["Policy Q&A", "Ticket Triage", "Human Escalation"],
  },
  {
    id: "return-agent",
    name: "Return Agent",
    agentType: "Returns & Eligibility",
    status: "planned",
    description:
      "Return eligibility verification and return-request guidance grounded in order records.",
    plannedCapabilities: ["Return Eligibility", "Return Status", "Policy Enforcement"],
  },
  {
    id: "refund-agent",
    name: "Refund Agent",
    agentType: "Financial Refund Support",
    status: "planned",
    description:
      "Read-only refund status reporting with human-in-the-loop approval for financial actions.",
    plannedCapabilities: ["Refund Status", "Settlement Lookup", "Approval Required"],
  },
  {
    id: "product-agent",
    name: "Product Agent",
    agentType: "Catalog & Specifications",
    status: "planned",
    description:
      "Deep product specification Q&A, compatibility checks, and stock availability lookup.",
    plannedCapabilities: ["Specifications Q&A", "Variant Lookup", "Stock Check"],
  },
  {
    id: "supervisor-agent",
    name: "Supervisor Agent",
    agentType: "LangGraph Orchestrator",
    status: "planned",
    description:
      "Routes customer intents across specialized agents and enforces guardrails.",
    plannedCapabilities: ["Intent Routing", "Guardrail Enforcement", "Handoff Control"],
  },
];
