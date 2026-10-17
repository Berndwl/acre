"""Generic Data Provider Abstraction for ACRE Generative UI Reference App (v7.0-GA).

Supports:
- Local in-memory fixtures for all 60 component types
- Clearly labeled synthetic demonstration datasets
- Typed data records (tasks, events, financial metrics, transactions, products, team members)
- User-provided data overlays
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class DataProviderResult:
    dataset_id: str
    records: List[Dict[str, Any]]
    total_count: int
    is_synthetic: bool = True
    provenance_notice: str = "DEMONSTRATION FIXTURE DATA (ACRE v7.0-GA Synthetic Store)"


class ReferenceDataProvider:
    """Provides structured data fixtures and in-memory stores for all component families."""

    def __init__(self) -> None:
        self._stores: Dict[str, List[Dict[str, Any]]] = self._build_default_stores()

    def get_dataset(self, dataset_id: str, limit: Optional[int] = None) -> DataProviderResult:
        """Retrieves records from a named dataset."""
        records = self._stores.get(dataset_id, [])
        if limit:
            records = records[:limit]
        return DataProviderResult(
            dataset_id=dataset_id,
            records=records,
            total_count=len(records),
            is_synthetic=True,
            provenance_notice="DEMONSTRATION FIXTURE DATA (ACRE v7.0-GA Synthetic Store)",
        )

    def _build_default_stores(self) -> Dict[str, List[Dict[str, Any]]]:
        return {
            "tasks": [
                {"id": "t1", "title": "Review Q3 financial comparison report", "completed": False, "priority": "high", "due": "14:00"},
                {"id": "t2", "title": "Send weekly release update to team", "completed": True, "priority": "medium", "due": "11:30"},
                {"id": "t3", "title": "Check server telemetry metrics", "completed": False, "priority": "low", "due": "17:00"},
                {"id": "t4", "title": "Prepare client demo for ACRE reference app", "completed": False, "priority": "high", "due": "16:00"},
            ],
            "calendar_events": [
                {"id": "ev1", "title": "Engineering Standup", "date": "2026-10-16", "time": "09:00", "duration": "30m", "person": "Team", "location": "Room 4A"},
                {"id": "ev2", "title": "Client Review with Lisa", "date": "2026-10-16", "time": "11:00", "duration": "45m", "person": "Lisa", "location": "Boardroom"},
                {"id": "ev3", "title": "Product Architecture Sync", "date": "2026-10-16", "time": "14:00", "duration": "60m", "person": "Sarah", "location": "Conf Room B"},
            ],
            "expenses": [
                {"name": "Cloud Infrastructure", "amount": "€ 6,200", "percentage": 41.7},
                {"name": "Team Payroll", "amount": "€ 5,500", "percentage": 37.0},
                {"name": "Software Licenses", "amount": "€ 2,150", "percentage": 14.5},
                {"name": "Office & Travel", "amount": "€ 1,000", "percentage": 6.8},
            ],
            "transactions": [
                {"date": "2026-10-14", "merchant": "AWS Cloud Services", "amount": "-€ 420.50", "category": "Infrastructure", "status": "settled"},
                {"date": "2026-10-12", "merchant": "Client Retainer Payment", "amount": "+€ 4,500.00", "category": "Income", "status": "settled"},
                {"date": "2026-10-10", "merchant": "Office Equipment B.V.", "amount": "-€ 189.90", "category": "Supplies", "status": "settled"},
                {"date": "2026-10-08", "merchant": "HuggingFace Hub Pro", "amount": "-€ 50.00", "category": "Software", "status": "settled"},
            ],
            "products": [
                {"id": "p1", "name": "Wireless Noise-Cancelling Headphones", "price": "€ 249.00", "rating": 4.9, "in_stock": True, "category": "Audio"},
                {"id": "p2", "name": "Ergonomic Mechanical Keyboard", "price": "€ 149.00", "rating": 4.8, "in_stock": True, "category": "Peripherals"},
                {"id": "p3", "name": "4K Ultra-Wide Monitor 34-inch", "price": "€ 599.00", "rating": 4.7, "in_stock": False, "category": "Displays"},
            ],
            "contacts": [
                {"name": "David Miller", "role": "Full-Stack Engineer", "email": "david@example.com", "dept": "Frontend"},
                {"name": "Elena Rostova", "role": "Systems Lead", "email": "elena@example.com", "dept": "Platform"},
                {"name": "Carlos Gomez", "role": "Research Scientist", "email": "carlos@example.com", "dept": "Semantics"},
                {"name": "Sarah Connor", "role": "Principal AI Architect", "email": "s.connor@example.com", "dept": "Architecture"},
            ],
            "metrics": [
                {"metric": "Monthly Recurring Revenue", "value": "€ 84,250", "delta": "+8.2%", "trend": "up", "period": "October 2026"},
                {"metric": "Active Paid Subscriptions", "value": "1,420", "delta": "+14.5%", "trend": "up", "period": "October 2026"},
                {"metric": "Server P95 Latency", "value": "0.317 ms", "delta": "-12.0%", "trend": "up", "period": "Real-time"},
                {"metric": "Customer Churn Rate", "value": "1.2%", "delta": "-0.4%", "trend": "up", "period": "Q3 2026"},
            ],
            "dashboard_metrics": [
                {"metric": "Today's Money", "value": "$53k", "delta": "+55%", "comparison": "than last week", "icon": "wallet", "trend": "up"},
                {"metric": "Today's Users", "value": "2,300", "delta": "+3%", "comparison": "than last month", "icon": "users", "trend": "up"},
                {"metric": "New Clients", "value": "3,462", "delta": "-2%", "comparison": "than yesterday", "icon": "user-plus", "trend": "down"},
                {"metric": "Sales", "value": "$103,430", "delta": "+5%", "comparison": "than yesterday", "icon": "shopping-cart", "trend": "up"},
                {"metric": "Orders", "value": "1,240", "delta": "+12%", "comparison": "than last week", "icon": "package", "trend": "up"},
            ],
            "projects": [
                {"id": "proj_1", "name": "Material XD Version", "budget": "$14,000", "status": "In Progress", "completion": 60, "members": ["David", "Elena"]},
                {"id": "proj_2", "name": "Add Progress Track", "budget": "$3,000", "status": "In Progress", "completion": 10, "members": ["Sarah"]},
                {"id": "proj_3", "name": "Fix Platform Errors", "budget": "Not set", "status": "Done", "completion": 100, "members": ["Carlos", "Elena"]},
                {"id": "proj_4", "name": "Launch Web App", "budget": "$20,500", "status": "Done", "completion": 100, "members": ["David", "Sarah"]},
                {"id": "proj_5", "name": "Redesign Ecommerce", "budget": "$500", "status": "In Progress", "completion": 25, "members": ["David"]},
            ],
            "orders_activity": [
                {"id": "act_1", "title": "$2400, Design changes", "timestamp": "22 DEC 7:20 PM", "type": "finance", "icon": "bell"},
                {"id": "act_2", "title": "New order #1832412", "timestamp": "21 DEC 11 PM", "type": "order", "icon": "code"},
                {"id": "act_3", "title": "Server payments for April", "timestamp": "21 DEC 9:34 PM", "type": "server", "icon": "server"},
                {"id": "act_4", "title": "New card added for order #4395137", "timestamp": "20 DEC 2:20 AM", "type": "payment", "icon": "credit-card"},
                {"id": "act_5", "title": "Unlock packages for development", "timestamp": "18 DEC 4:54 AM", "type": "package", "icon": "box"},
            ],
            "audit_logs": [
                {"id": "log_1", "timestamp": "2026-10-17 15:42:01", "user": "admin@acre.internal", "action": "API Key Generated", "resource": "Production Key", "ip": "192.168.1.10", "status": "success"},
                {"id": "log_2", "timestamp": "2026-10-17 14:10:22", "user": "david@acre.internal", "action": "Role Updated", "resource": "Elena -> Systems Lead", "ip": "192.168.1.15", "status": "success"},
                {"id": "log_3", "timestamp": "2026-10-17 12:05:49", "user": "system_worker", "action": "Schema Sync", "resource": "100 Component Registry", "ip": "127.0.0.1", "status": "success"},
            ],
        }


# Singleton data provider
DATA_PROVIDER = ReferenceDataProvider()
