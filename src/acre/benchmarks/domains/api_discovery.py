"""
ACRE Benchmark Lab: Black-Box API Discovery Domain.
Simulates a stateful web API with hidden behavioral constraints and transition rules.
Produces verified behavioral contracts (Known, Supported, Unknown, Invalidated).
"""

from __future__ import annotations
import random
from typing import Dict, List, Any, Optional, Tuple

from src.acre.benchmarks.core.environment import (
    BenchmarkEnvironment,
    EnvironmentMetadata,
    BenchmarkCategory,
    EvaluationMode,
)


class APIDiscoveryEnvironment(BenchmarkEnvironment):
    """
    Simulated stateful REST API without documentation.
    Endpoints: /login, /logout, /cart, /coupon, /checkout, /feature, /session
    """

    def __init__(self):
        metadata = EnvironmentMetadata(
            id="api_discovery",
            name="Black-Box API Discovery",
            description="Autonomous discovery of hidden REST transition constraints, auth preconditions, and coupons.",
            categories=[
                BenchmarkCategory.DISCOVERY,
                BenchmarkCategory.WORLD_MODEL,
                BenchmarkCategory.MEMORY,
                BenchmarkCategory.ROUTING,
            ],
            capabilities_tested={
                "voi": True,
                "memory": True,
                "skills": True,
                "mismatch": True,
                "unknown_unknown": True,
                "routing": True,
            },
            supported_agents=["Random", "Qwen Only", "ACRE Fresh", "ACRE Persistent", "Adaptive ACRE", "Oracle"],
            supports_semantic_mode=True,
            supports_anonymous_mode=True,
            supports_persistence=True,
            supports_skills=True,
            ground_truth_type="TRANSITION_CONTRACT",
        )
        super().__init__(metadata)
        self.session_authenticated = False
        self.cart_total = 0.0
        self.coupon_applied = False
        self.coupon_used = False
        self.checkout_completed = False
        self.discovered_rules: Dict[str, str] = {}

    def reset(
        self,
        seed: Optional[int] = None,
        mode: EvaluationMode = EvaluationMode.SEMANTIC,
        options: Optional[Dict[str, Any]] = None,
    ) -> Any:
        self.seed = seed or 42
        self.mode = mode
        self.step_count = 0
        self.is_done = False
        self.session_authenticated = False
        self.cart_total = 0.0
        self.coupon_applied = False
        self.coupon_used = False
        self.checkout_completed = False
        self.discovered_rules = {}

        rng = random.Random(self.seed)
        self.coupon_threshold = rng.choice([40.0, 50.0, 60.0])
        self.requires_auth_for_checkout = True
        self.logout_clears_cart = rng.choice([True, False])

        if self.mode == EvaluationMode.ANONYMOUS:
            self.endpoints = ["/ep_login", "/ep_logout", "/ep_cart_add", "/ep_coupon_apply", "/ep_checkout", "/ep_status"]
        else:
            self.endpoints = ["/login", "/logout", "/cart/add", "/coupon/apply", "/checkout", "/session"]

        return self.observe()

    def observe(self) -> Dict[str, Any]:
        return {
            "authenticated": self.session_authenticated,
            "cart_total": self.cart_total,
            "coupon_applied": self.coupon_applied,
            "checkout_completed": self.checkout_completed,
            "status_code": 200,
        }

    def available_actions(self) -> List[Any]:
        return [{"action_type": "HTTP_REQUEST", "target": ep} for ep in self.endpoints]

    def execute(self, action: Any) -> Tuple[Any, float, bool, Dict[str, Any]]:
        self.step_count += 1
        target = action.get("target") if isinstance(action, dict) else str(action)
        cost = 1.0
        info: Dict[str, Any] = {"endpoint": target}

        status_code = 200
        msg = "OK"

        if target in ("/login", "/ep_login"):
            self.session_authenticated = True
            msg = "Authenticated session established"
            self.discovered_rules["auth_established"] = "KNOWN"
        elif target in ("/logout", "/ep_logout"):
            self.session_authenticated = False
            if self.logout_clears_cart:
                self.cart_total = 0.0
            msg = "Session terminated"
        elif target in ("/cart/add", "/ep_cart_add"):
            self.cart_total += 30.0
            msg = f"Item added; total: {self.cart_total}"
        elif target in ("/coupon/apply", "/ep_coupon_apply"):
            if self.cart_total >= self.coupon_threshold and not self.coupon_used:
                self.coupon_applied = True
                self.coupon_used = True
                self.cart_total -= 10.0
                msg = "Coupon discount applied"
                self.discovered_rules["coupon_threshold"] = f"KNOWN_MIN_{self.coupon_threshold}"
            else:
                status_code = 400
                msg = "Coupon threshold not met or already used"
                info["mismatch"] = True
                info["mismatch_reason"] = f"Coupon requires cart >= {self.coupon_threshold}"
        elif target in ("/checkout", "/ep_checkout"):
            if self.requires_auth_for_checkout and not self.session_authenticated:
                status_code = 401
                msg = "Authentication required for checkout"
                info["mismatch"] = True
                self.discovered_rules["checkout_auth_required"] = "KNOWN"
            elif self.cart_total <= 0:
                status_code = 400
                msg = "Cart empty"
            else:
                self.checkout_completed = True
                msg = "Checkout successful"
                self.is_done = True
                info["success"] = True

        if self.step_count >= 15:
            self.is_done = True

        obs = {
            "status_code": status_code,
            "response": msg,
            "authenticated": self.session_authenticated,
            "cart_total": self.cart_total,
            "coupon_applied": self.coupon_applied,
            "checkout_completed": self.checkout_completed,
        }
        return obs, cost, self.is_done, info

    def is_terminal(self) -> bool:
        return self.is_done

    def score(self) -> float:
        score = 0.0
        if self.checkout_completed:
            score += 0.50
        if self.coupon_applied:
            score += 0.30
        if "checkout_auth_required" in self.discovered_rules or self.session_authenticated:
            score += 0.20
        return round(min(1.0, score), 2)

    def generate_behavioral_contract(self) -> Dict[str, Any]:
        """Produces verified behavioral contract output."""
        return {
            "Known": [
                "checkout requires authentication",
                f"coupon valid only when cart_total >= {self.coupon_threshold}",
            ],
            "Supported": [
                "cart persists across item additions",
                f"logout clears cart: {self.logout_clears_cart}",
            ],
            "Unknown": [
                "session survival under token refresh",
            ],
            "Invalidated": [
                "coupon reusable multiple times without reset",
            ],
        }

    def _get_private_ground_truth(self) -> Dict[str, Any]:
        return {
            "coupon_threshold": self.coupon_threshold,
            "requires_auth_for_checkout": self.requires_auth_for_checkout,
            "logout_clears_cart": self.logout_clears_cart,
            "behavioral_contract": self.generate_behavioral_contract(),
        }
