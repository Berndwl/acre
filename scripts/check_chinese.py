import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

from acre.reference_app.universal_grounder import UniversalSchemaGrounder

g = UniversalSchemaGrounder()

q = "显示今天的待办任务和明天的日程安排"
print("Query:", q)
pipe_res = g.pipeline.process(q)
print("Pipeline intents:", pipe_res.intents)
print("Pipeline components:", pipe_res.components)

# Check clauses
split_pat = r"(?<=\S)(?:,\s*and\s+|,\s*en\s+|,\s*und\s+|,\s*et\s+|,\s*y\s+|\s+and\s+|\s+en\s+|\s+und\s+|\s+et\s+|\s+y\s+|[,;]|\s+plus\s+|\s+also\s+|以及)"
clauses = re.split(split_pat, q)
print("Clauses with standard split:", clauses)
for c in clauses:
    print("  clause:", c, "-> match:", g._match_single_clause(c.strip(), pipe_res.canonical_graph))
