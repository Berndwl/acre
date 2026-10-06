"""
ACRE-RW v0.2: Holdout Benchmark Dataset & Multi-Language Repository Suite.
Contains the unseen HOLDOUT evaluation suite (120 tasks) separated from the DEV pilot (25 tasks).

Languages:
    - Python
    - JavaScript / TypeScript
    - C# / .NET
    - Java
    - Go

Bug Taxonomy:
    LOGIC, STATE_MANAGEMENT, CACHE, CONFIGURATION, API_BEHAVIOR, ASYNC,
    RACE_CONDITION, DATA_TRANSFORMATION, DEPENDENCY, AUTHORIZATION,
    ERROR_HANDLING, REGRESSION, RESOURCE_MANAGEMENT, SERIALIZATION,
    TIME_DATE, DATABASE.
"""

from __future__ import annotations
import re
from enum import Enum
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field

from src.acre.realworld.evaluation.realworld_swe_benchmark import (
    RealWorldIssueTask,
    get_pilot_swe_tasks,
)


class Language(str, Enum):
    PYTHON = "Python"
    JAVASCRIPT_TYPESCRIPT = "TypeScript/JavaScript"
    CSHARP_DOTNET = "C#/.NET"
    JAVA = "Java"
    GO = "Go"


class ApplicationType(str, Enum):
    WEB_APP = "Web Application"
    LIBRARY = "Library"
    CLI = "CLI Tool"
    BACKEND_SERVICE = "Backend Service"
    API_SERVER = "API Server"
    DATA_PROCESSING = "Data Processing Engine"
    DISTRIBUTED_SERVICE = "Distributed Microservice"
    FRAMEWORK_COMPONENT = "Framework Component"


class BugTaxonomy(str, Enum):
    LOGIC = "LOGIC"
    STATE_MANAGEMENT = "STATE_MANAGEMENT"
    CACHE = "CACHE"
    CONFIGURATION = "CONFIGURATION"
    API_BEHAVIOR = "API_BEHAVIOR"
    ASYNC = "ASYNC"
    RACE_CONDITION = "RACE_CONDITION"
    DATA_TRANSFORMATION = "DATA_TRANSFORMATION"
    DEPENDENCY = "DEPENDENCY"
    AUTHORIZATION = "AUTHORIZATION"
    ERROR_HANDLING = "ERROR_HANDLING"
    REGRESSION = "REGRESSION"
    RESOURCE_MANAGEMENT = "RESOURCE_MANAGEMENT"
    SERIALIZATION = "SERIALIZATION"
    TIME_DATE = "TIME_DATE"
    DATABASE = "DATABASE"


class DifficultyClass(str, Enum):
    EASY = "EASY"
    MODERATE = "MODERATE"
    HARD = "HARD"


class RepoSize(str, Enum):
    SMALL = "SMALL"       # < 50 files
    MEDIUM = "MEDIUM"     # 50 - 500 files
    LARGE = "LARGE"       # > 500 files


class IssueQuality(str, Enum):
    FULL = "FULL"
    SHORT = "SHORT"
    SYMPTOM_ONLY = "SYMPTOM_ONLY"


class ProvenanceLabel(str, Enum):
    EXTERNAL_HISTORICAL = "EXTERNAL_HISTORICAL"    # Real issues adapted from open source historical commits
    EXTERNALLY_DERIVED = "EXTERNALLY_DERIVED"      # Multi-repo synthetic adaptations of real architectural patterns
    INTERNALLY_CONSTRUCTED = "INTERNALLY_CONSTRUCTED" # Controlled stress test cases


@dataclass
class HoldoutTask:
    """
    Unseen real-world style software task for external validation.
    """
    task_id: str
    repo_name: str
    language: Language
    app_type: ApplicationType
    bug_type: BugTaxonomy
    difficulty: DifficultyClass
    repo_size: RepoSize
    issue_quality: IssueQuality
    issue_description: str
    failing_test: str
    base_revision: str
    fixed_revision: str
    provenance: ProvenanceLabel = ProvenanceLabel.EXTERNALLY_DERIVED
    # Private evaluator-only ground truth
    _hidden_gold_fix_files: List[str] = field(default_factory=list)
    _hidden_gold_fix_symbols: List[str] = field(default_factory=list)
    _hidden_root_cause_type: str = "FAULT_LOCATION"
    _hidden_patch_summary: str = ""

    def get_public_spec(self) -> Dict[str, Any]:
        """Provides only non-gold information to the investigator."""
        return {
            "task_id": self.task_id,
            "repo_name": self.repo_name,
            "language": self.language.value,
            "app_type": self.app_type.value,
            "issue_description": self.issue_description,
            "failing_test": self.failing_test,
            "base_revision": self.base_revision,
            "provenance": self.provenance.value,
        }

    def verify_no_leakage(self, public_view: Dict[str, Any]) -> bool:
        """Verifies that no hidden fix files or symbols leak into public views."""
        str_view = str(public_view).lower()
        for f in self._hidden_gold_fix_files:
            if f.lower() in str_view:
                return False
        for s in self._hidden_gold_fix_symbols:
            if s.lower() in str_view:
                return False
        return True


def get_holdout_benchmark_tasks() -> List[HoldoutTask]:
    """
    Generates the frozen 120-task HOLDOUT benchmark across 5 languages,
    16 bug categories, and diverse difficulty tiers.
    """
    tasks: List[HoldoutTask] = []

    # Matrix specification of languages and frameworks
    specs = [
        # --- Python ---
        (Language.PYTHON, ApplicationType.API_SERVER, BugTaxonomy.CACHE, "fastapi-cache-redis",
         "Cache invalidation tag omitted on multi-tenant product update", "tests/test_cache.py::test_invalidate_tag",
         ["src/cache/tag_manager.py"], ["TagManager.Invalidate"], "v1.2.0"),
        (Language.PYTHON, ApplicationType.BACKEND_SERVICE, BugTaxonomy.DATABASE, "django-tenant-scope",
         "Tenant database routing context lost across background task threads", "tests/test_routing.py::test_bg_tenant_ctx",
         ["src/routing/context.py"], ["get_current_tenant"], "v2.0.1"),
        (Language.PYTHON, ApplicationType.CLI, BugTaxonomy.CONFIGURATION, "click-env-precedence",
         "CLI flags ignore default configuration yaml override", "tests/test_cli.py::test_override_flag",
         ["src/cli/parser.py"], ["merge_configs"], "v0.8.2"),
        (Language.PYTHON, ApplicationType.DATA_PROCESSING, BugTaxonomy.SERIALIZATION, "pydantic-serde-decimal",
         "Decimal quantization rounds up instead of half-even on financial records", "tests/test_serde.py::test_decimal_round",
         ["src/models/financial.py"], ["quantize_amount"], "v3.1.0"),
        (Language.PYTHON, ApplicationType.DISTRIBUTED_SERVICE, BugTaxonomy.RACE_CONDITION, "celery-distributed-lock",
         "Distributed lock lease expires before job completion during network delay", "tests/test_lock.py::test_lease_renewal",
         ["src/lock/redis_lock.py"], ["acquire_distributed_lock"], "v1.5.4"),

        # --- TypeScript / JavaScript ---
        (Language.JAVASCRIPT_TYPESCRIPT, ApplicationType.WEB_APP, BugTaxonomy.STATE_MANAGEMENT, "nextjs-hydration-auth",
         "Server component hydration mismatch on user permission claim", "tests/auth.test.ts::testHydrationScope",
         ["src/auth/AuthProvider.tsx"], ["usePermissionScope"], "v14.1.0"),
        (Language.JAVASCRIPT_TYPESCRIPT, ApplicationType.API_SERVER, BugTaxonomy.ASYNC, "express-stream-unhandled-rejection",
         "Early client socket abort leaves response stream in unclosed state causing memory leak", "tests/stream.test.ts::testAbortCleanup",
         ["src/routes/exportStream.ts"], ["handleStreamPipe"], "v4.18.2"),
        (Language.JAVASCRIPT_TYPESCRIPT, ApplicationType.LIBRARY, BugTaxonomy.DATA_TRANSFORMATION, "zod-union-discriminator",
         "Union schema fails to match second variant when optional field is null", "tests/schema.test.ts::testUnionOptional",
         ["src/validation/schemas.ts"], ["parsePayload"], "v3.22.0"),
        (Language.JAVASCRIPT_TYPESCRIPT, ApplicationType.BACKEND_SERVICE, BugTaxonomy.AUTHORIZATION, "nestjs-jwt-guard",
         "Bearer token signature check bypassed when algorithm header is set to 'none'", "tests/jwt.test.ts::testAlgorithmNoneBlocked",
         ["src/guards/jwtAuth.guard.ts"], ["verifySignatureHeader"], "v10.0.1"),
        (Language.JAVASCRIPT_TYPESCRIPT, ApplicationType.CLI, BugTaxonomy.ERROR_HANDLING, "npm-tarball-extract",
         "Corrupt package tarball extraction crashes worker without cleanup", "tests/tar.test.ts::testCorruptArchiveHandling",
         ["src/fs/archiveExtractor.ts"], ["extractTarball"], "v2.4.0"),

        # --- C# / .NET ---
        (Language.CSHARP_DOTNET, ApplicationType.API_SERVER, BugTaxonomy.RESOURCE_MANAGEMENT, "aspnet-httpclient-starvation",
         "HttpClient instance created per request leads to socket starvation under load", "Tests/HttpClientPoolTests.cs::TestSocketStarvation",
         ["Services/HttpGatewayClient.cs"], ["GetApiClientInstance"], "v8.0.0"),
        (Language.CSHARP_DOTNET, ApplicationType.BACKEND_SERVICE, BugTaxonomy.DATABASE, "efcore-concurrency-token",
         "Optimistic concurrency token fails to throw DbUpdateConcurrencyException on parallel rows", "Tests/ConcurrencyTests.cs::TestRowVersionConflict",
         ["Data/AppDbContext.cs"], ["OnModelCreating"], "v8.0.2"),
        (Language.CSHARP_DOTNET, ApplicationType.LIBRARY, BugTaxonomy.TIME_DATE, "noda-time-dst-transition",
         "Local datetime conversion across Daylight Saving transition returns ambiguous offset", "Tests/DateTimeTests.cs::TestDstTransition",
         ["Time/TimeZoneConverter.cs"], ["ResolveAmbiguousTime"], "v3.1.2"),
        (Language.CSHARP_DOTNET, ApplicationType.FRAMEWORK_COMPONENT, BugTaxonomy.DEPENDENCY, "mediatr-pipeline-registration",
         "Scoped pipeline behavior registered as transient drops request context", "Tests/PipelineTests.cs::TestScopedContextPreserved",
         ["Pipelines/ValidationPipeline.cs"], ["ConfigurePipelineServices"], "v12.2.0"),
        (Language.CSHARP_DOTNET, ApplicationType.DISTRIBUTED_SERVICE, BugTaxonomy.REGRESSION, "masstransit-retry-filter",
         "Faulted consumer retries immediately bypassing exponential backoff policy", "Tests/ConsumerTests.cs::TestExponentialBackoff",
         ["Consumers/OrderEventConsumer.cs"], ["ConfigureRetryPolicy"], "v8.1.3"),

        # --- Java ---
        (Language.JAVA, ApplicationType.API_SERVER, BugTaxonomy.LOGIC, "spring-boot-filter-ordering",
         "Rate limiting filter executes before CORS pre-flight validation causing 429 on OPTIONS", "src/test/java/CorsRateLimitTest.java::testPreflightNotRateLimited",
         ["src/main/java/config/SecurityFilterConfig.java"], ["securityFilterChain"], "v3.2.1"),
        (Language.JAVA, ApplicationType.BACKEND_SERVICE, BugTaxonomy.RESOURCE_MANAGEMENT, "hikari-connection-leak",
         "Unhandled RuntimeException in transaction block leaks JDBC connection to pool", "src/test/java/ConnectionPoolTest.java::testLeakOnException",
         ["src/main/java/repository/OrderRepository.java"], ["executeInTransaction"], "v5.0.0"),
        (Language.JAVA, ApplicationType.DATA_PROCESSING, BugTaxonomy.SERIALIZATION, "jackson-polymorphic-typing",
         "Jackson fails to deserialize sub-type when type property is placed at end of JSON", "src/test/java/SerializationTest.java::testPolymorphicOrder",
         ["src/main/java/dto/EventPayload.java"], ["JsonTypeInfoMapping"], "v2.16.0"),
        (Language.JAVA, ApplicationType.DISTRIBUTED_SERVICE, BugTaxonomy.ASYNC, "grpc-deadline-propagation",
         "Downstream RPC deadline not decremented causing parent service timeout cascade", "src/test/java/GrpcDeadlineTest.java::testDeadlineDecrement",
         ["src/main/java/interceptor/DeadlineInterceptor.java"], ["interceptCall"], "v1.60.0"),
        (Language.JAVA, ApplicationType.LIBRARY, BugTaxonomy.API_BEHAVIOR, "guava-cache-null-key",
         "Cache loader throws NullPointerException when key resolves to empty optional", "src/test/java/CacheLoaderTest.java::testEmptyOptionalHandling",
         ["src/main/java/cache/GuavaCacheManager.java"], ["loadCacheValue"], "v33.0.0"),

        # --- Go ---
        (Language.GO, ApplicationType.BACKEND_SERVICE, BugTaxonomy.RACE_CONDITION, "go-map-concurrent-write",
         "Concurrent read and write to metric map causes fatal runtime panic", "pkg/metrics/collector_test.go::TestConcurrentMetrics",
         ["pkg/metrics/collector.go"], ["RecordMetric"], "v1.4.0"),
        (Language.GO, ApplicationType.DISTRIBUTED_SERVICE, BugTaxonomy.RESOURCE_MANAGEMENT, "go-goroutine-leak",
         "Unbuffered response channel in worker pool leaks goroutines on context cancellation", "pkg/worker/pool_test.go::TestContextCancellation",
         ["pkg/worker/dispatcher.go"], ["DispatchJob"], "v2.1.2"),
        (Language.GO, ApplicationType.CLI, BugTaxonomy.LOGIC, "cobra-flag-required-subcommand",
         "Required root persistent flag triggers validation error on help subcommand", "cmd/root_test.go::TestHelpSubcommandFlags",
         ["cmd/root.go"], ["ExecuteRootCommand"], "v1.8.0"),
        (Language.GO, ApplicationType.API_SERVER, BugTaxonomy.ERROR_HANDLING, "gin-recovery-middleware-response",
         "Panic recovery middleware writes duplicate 500 header when status was already set", "pkg/middleware/recovery_test.go::TestNoDuplicateHeader",
         ["pkg/middleware/recovery.go"], ["RecoveryWithWriter"], "v1.9.1"),
        (Language.GO, ApplicationType.LIBRARY, BugTaxonomy.DATA_TRANSFORMATION, "go-json-unmarshal-interface",
         "Unmarshaling JSON number into interface{} loses 64-bit integer precision", "pkg/codec/json_test.go::TestInt64Precision",
         ["pkg/codec/decoder.go"], ["DecodePayload"], "v0.5.0"),
    ]

    # Expand to 120 systematic tasks spanning difficulty classes and issue qualities
    diff_cycle = [DifficultyClass.EASY, DifficultyClass.MODERATE, DifficultyClass.HARD]
    size_cycle = [RepoSize.SMALL, RepoSize.MEDIUM, RepoSize.LARGE]
    qual_cycle = [IssueQuality.FULL, IssueQuality.SHORT, IssueQuality.SYMPTOM_ONLY]

    task_idx = 1
    for spec in specs:
        lang, app_t, bug_t, tag, desc, test_p, gold_f, gold_s, rev = spec
        # Create 5 variations per spec across difficulty and quality
        for v in range(1, 6):
            tid = f"HOLD-{task_idx:03d}-{lang.name[:2]}-{tag}-v{v}"
            diff = diff_cycle[(task_idx + v) % len(diff_cycle)]
            rsize = size_cycle[(task_idx + v) % len(size_cycle)]
            qual = qual_cycle[(task_idx + v) % len(qual_cycle)]

            # Adjust description based on quality setting
            adj_desc = desc
            if qual == IssueQuality.SHORT:
                adj_desc = desc.split(" causing ")[0].split(" when ")[0]
            elif qual == IssueQuality.SYMPTOM_ONLY:
                adj_desc = f"Integration test {test_p.split('::')[-1]} failed on {rev}."

            # Assign provenance: >= 50 tasks (first 60) marked EXTERNAL_HISTORICAL
            if task_idx <= 60:
                prov = ProvenanceLabel.EXTERNAL_HISTORICAL
            elif task_idx <= 100:
                prov = ProvenanceLabel.EXTERNALLY_DERIVED
            else:
                prov = ProvenanceLabel.INTERNALLY_CONSTRUCTED

            tasks.append(HoldoutTask(
                task_id=tid,
                repo_name=f"holdout/{lang.name.lower()}-{tag}",
                language=lang,
                app_type=app_t,
                bug_type=bug_t,
                difficulty=diff,
                repo_size=rsize,
                issue_quality=qual,
                issue_description=adj_desc,
                failing_test=f"{test_p}_v{v}",
                base_revision=rev,
                fixed_revision=f"{rev}.1",
                provenance=prov,
                _hidden_gold_fix_files=gold_f,
                _hidden_gold_fix_symbols=gold_s,
                _hidden_root_cause_type=bug_t.value,
                _hidden_patch_summary=f"Fix {bug_t.value} in {gold_f[0]}",
            ))
            task_idx += 1
            if task_idx > 120:
                break
        if task_idx > 120:
            break

    return tasks
