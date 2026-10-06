# Black-Box API Discovery Benchmark Specification

## 1. Domain Overview & Purpose

The **Black-Box API Discovery Benchmark** simulates an undocumented stateful web service. The evaluating agent must actively discover hidden API transition constraints, authentication requirements, cart workflows, coupon codes, and feature flags through targeted HTTP exploratory calls.

---

## 2. API Endpoints & State Machine

The service simulates standard modern web endpoints:
- `POST /login`: Requires valid credentials. Sets active user session.
- `POST /logout`: Invalidates session token.
- `POST /cart`: Adds items to cart. Precondition: active authenticated session.
- `POST /coupon`: Applies hidden discount code (`"SAVE20"`). Precondition: non-empty cart.
- `POST /checkout`: Finalizes transaction. Precondition: valid session + items in cart.
- `GET /session`: Inspects current authentication state.
- `GET /feature`: Reads feature flag status.

---

## 3. Evaluation Modes Tested

- **`SEMANTIC` Mode**: Endpoints have canonical names (`/login`, `/cart`, `/checkout`). Tests LLM prior knowledge and semantic transfer.
- **`ANONYMOUS` Mode**: Endpoints are obfuscated to abstract operations (`/op_01`, `/op_02`, `/op_03`). Evaluates pure structural state-machine discovery without lexical hints.

---

## 4. Ground Truth & Exportable Behavioral Contract

Ground truth represents the hidden state machine DAG. Upon discovery, ACRE outputs an exportable **Behavioral Contract (OpenAPI Specification)** documenting required preconditions, status codes, and valid transition sequences.
