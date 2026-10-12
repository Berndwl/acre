import { AcreClient } from "../src/index.ts";

type CaseContext = {
  authorizedCase: { id: string; mortgageAmount: number; primaryIncome: number };
};

const acre = new AcreClient<CaseContext>({
  baseUrl: process.env.ACRE_URL || "http://127.0.0.1:8000"
});

acre.local.register({
  capability: {
    id: "case.read_summary",
    description: "Read the summary of the case authorized by the host application.",
    operationClass: "READ",
    sideEffect: "READ_ONLY",
    arguments: { type: "object", properties: {}, additionalProperties: false },
    output: {
      type: "object",
      properties: {
        mortgage_amount: { type: "number", title: "Huidige hypotheek", "x-currency": "EUR" },
        primary_income: { type: "number", title: "Primair inkomen", "x-currency": "EUR" }
      },
      required: ["mortgage_amount", "primary_income"],
      additionalProperties: false
    }
  },
  handler: async (_arguments, context) => ({
    mortgage_amount: context.localContext.authorizedCase.mortgageAmount,
    primary_income: context.localContext.authorizedCase.primaryIncome
  })
});

const result = await acre.runs.run({
  goal: "Hoe hoog is de huidige hypotheek?",
  executionMode: "BYO_EXECUTOR",
  capabilityMode: "EXPLICIT",
  capabilities: ["case.read_summary"],
  semanticPolicy: "NO_MODEL",
  response: { mode: "ANSWER" }
}, {
  localContext: {
    authorizedCase: { id: "CASE-123", mortgageAmount: 325000, primaryIncome: 65000 }
  }
});

console.log(result.answer?.text);

