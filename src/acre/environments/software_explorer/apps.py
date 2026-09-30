"""
Software Explorer: Simulated Applications & State Machines.
Includes:
1. Authentication App (3 invalid logins -> LOCKED, session expiry)
2. Shopping Cart App (coupon threshold, cart empty invalidation)
3. Feature Flags App (flag combinations producing UI, pricing, or runtime bugs)
4. Quote API (business pricing rules)
"""

from __future__ import annotations
import random
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field


@dataclass
class StateTransition:
    from_state: str
    action: str
    to_state: str
    output_message: str
    is_regression: bool = False


class SimulatedAuthApp:
    """
    Simulated Authentication State Machine.
    States: ANONYMOUS, AUTHENTICATED, LOCKED, EXPIRED_SESSION
    Hidden rule: 3 consecutive invalid logins -> LOCKED
    """
    STATES = ["ANONYMOUS", "AUTHENTICATED", "LOCKED", "EXPIRED_SESSION"]
    ACTIONS = ["login_valid", "login_invalid", "logout", "refresh", "wait_timeout", "reset_password"]

    def __init__(self, with_regression: bool = False):
        self.with_regression = with_regression
        self.current_state = "ANONYMOUS"
        self.consecutive_invalid = 0
        self.history: List[StateTransition] = []

    def reset(self):
        self.current_state = "ANONYMOUS"
        self.consecutive_invalid = 0
        self.history.clear()

    def execute_action(self, action: str) -> StateTransition:
        prev = self.current_state
        out_msg = "OK"
        is_reg = False

        if action == "login_valid":
            if self.current_state in ("ANONYMOUS", "EXPIRED_SESSION"):
                self.current_state = "AUTHENTICATED"
                self.consecutive_invalid = 0
                out_msg = "Welcome! User authenticated."
            elif self.current_state == "LOCKED":
                out_msg = "Account is locked. Cannot login."
            else:
                out_msg = "Already authenticated."

        elif action == "login_invalid":
            if self.current_state in ("ANONYMOUS", "EXPIRED_SESSION"):
                self.consecutive_invalid += 1
                # Regression check: In regressed version, 2 invalid logins locks instead of 3
                threshold = 2 if self.with_regression else 3
                if self.consecutive_invalid >= threshold:
                    self.current_state = "LOCKED"
                    out_msg = "Security trigger: Account locked after repeated failed attempts."
                    if self.with_regression and self.consecutive_invalid == 2:
                        is_reg = True
                else:
                    self.current_state = "ANONYMOUS"
                    out_msg = f"Invalid credentials. Attempt {self.consecutive_invalid}/{threshold}."
            elif self.current_state == "LOCKED":
                out_msg = "Account locked."

        elif action == "logout":
            if self.current_state == "AUTHENTICATED":
                self.current_state = "ANONYMOUS"
                out_msg = "Logged out successfully."
            else:
                out_msg = "Cannot logout; not logged in."

        elif action == "refresh":
            if self.current_state == "AUTHENTICATED":
                out_msg = "Session refreshed."
            elif self.current_state == "ANONYMOUS":
                out_msg = "Cannot refresh anonymous session."
            elif self.current_state == "EXPIRED_SESSION":
                out_msg = "Session expired. Please re-login."

        elif action == "wait_timeout":
            if self.current_state == "AUTHENTICATED":
                self.current_state = "EXPIRED_SESSION"
                out_msg = "Session timed out."
            else:
                out_msg = "Timer elapsed."

        elif action == "reset_password":
            self.current_state = "ANONYMOUS"
            self.consecutive_invalid = 0
            out_msg = "Password reset. Account unlocked."

        trans = StateTransition(
            from_state=prev,
            action=action,
            to_state=self.current_state,
            output_message=out_msg,
            is_regression=is_reg,
        )
        self.history.append(trans)
        return trans


class SimulatedShoppingCartApp:
    """
    Simulated Shopping Cart State Machine.
    States: empty, items, discounted, checkout, paid, cancelled
    Hidden rules: coupon works only if total > $50; checkout locks price.
    """
    STATES = ["empty", "items", "discounted", "checkout", "paid", "cancelled"]
    ACTIONS = ["add_item", "remove_item", "apply_coupon", "proceed_checkout", "pay", "cancel"]

    def __init__(self, with_regression: bool = False):
        self.with_regression = with_regression
        self.current_state = "empty"
        self.item_count = 0
        self.cart_total = 0.0
        self.coupon_applied = False
        self.history: List[StateTransition] = []

    def reset(self):
        self.current_state = "empty"
        self.item_count = 0
        self.cart_total = 0.0
        self.coupon_applied = False
        self.history.clear()

    def execute_action(self, action: str) -> StateTransition:
        prev = self.current_state
        msg = "OK"
        is_reg = False

        if action == "add_item":
            if self.current_state in ("empty", "items", "discounted"):
                self.item_count += 1
                self.cart_total += 30.0
                if self.coupon_applied:
                    self.current_state = "discounted"
                else:
                    self.current_state = "items"
                msg = f"Added item. Cart has {self.item_count} items (Total: ${self.cart_total})."

        elif action == "remove_item":
            if self.item_count > 0:
                self.item_count -= 1
                self.cart_total = max(0.0, self.cart_total - 30.0)
                if self.item_count == 0:
                    self.current_state = "empty"
                    self.coupon_applied = False
                    msg = "Cart is now empty. Coupon invalidated."
                else:
                    msg = f"Item removed. Items: {self.item_count} (Total: ${self.cart_total})."

        elif action == "apply_coupon":
            # Regression check: In regressed version, coupon fails regardless of total!
            if self.with_regression:
                msg = "Coupon rejected (BUG: Discount engine offline)."
                is_reg = True
            elif self.cart_total >= 50.0:
                self.coupon_applied = True
                self.current_state = "discounted"
                msg = "Coupon applied! 20% discount activated."
            else:
                msg = f"Coupon requires minimum $50 total (current: ${self.cart_total})."

        elif action == "proceed_checkout":
            if self.item_count > 0:
                self.current_state = "checkout"
                msg = "Proceeded to checkout. Price locked."

        elif action == "pay":
            if self.current_state == "checkout":
                self.current_state = "paid"
                msg = "Payment successful. Order confirmed."

        elif action == "cancel":
            self.current_state = "cancelled"
            msg = "Order cancelled."

        trans = StateTransition(
            from_state=prev,
            action=action,
            to_state=self.current_state,
            output_message=msg,
            is_regression=is_reg,
        )
        self.history.append(trans)
        return trans


class SimulatedFeatureFlagsApp:
    """
    Simulated Feature Flags System.
    Flags: A, B, C, D
    Interactions:
    A and C -> new_checkout_ui
    B and not D -> experimental_pricing
    A and B and D -> runtime_exception_bug
    """
    FLAGS = ["flag_a", "flag_b", "flag_c", "flag_d"]

    def __init__(self, with_regression: bool = False):
        self.with_regression = with_regression
        self.flags = {f: 0 for f in self.FLAGS}
        self.current_state = "NORMAL_OPERATIONS"

    def reset(self):
        self.flags = {f: 0 for f in self.FLAGS}
        self.current_state = "NORMAL_OPERATIONS"

    def toggle_flag(self, flag: str):
        if flag in self.flags:
            self.flags[flag] = 1 - self.flags[flag]

    def test_system_request(self) -> Dict[str, Any]:
        a = self.flags["flag_a"]
        b = self.flags["flag_b"]
        c = self.flags["flag_c"]
        d = self.flags["flag_d"]

        is_bug = False
        if a == 1 and b == 1 and d == 1:
            self.current_state = "RUNTIME_EXCEPTION_500"
            is_bug = True
            msg = "FATAL: Null pointer exception in payment orchestrator."
        elif a == 1 and c == 1:
            self.current_state = "NEW_CHECKOUT_ACTIVE"
            msg = "Rendered New Checkout UI v2."
        elif b == 1 and d == 0:
            self.current_state = "EXPERIMENTAL_PRICING"
            msg = "Dynamic surge pricing applied."
        else:
            self.current_state = "STANDARD_CHECKOUT"
            msg = "Default checkout path."

        return {
            "system_state": self.current_state,
            "status_code": 500 if is_bug else 200,
            "message": msg,
            "is_bug_triggered": is_bug,
        }
