"""Writes docs/diagrams/architecture.drawio (9 pages). Run: python scripts/generate_diagrams.py
Export: draw.io -x -f png -p <page, from 1> -o docs/diagrams/<n>.png docs/diagrams/architecture.drawio
"""

import pathlib
from xml.sax.saxutils import escape

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "architecture.drawio"

# One color meaning on every page
OURS = "#1971C2"  # built in this repo
EXT = "#E8590C"  # outside systems and people's tools
DATA = "#2B8A3E"  # data stores, queues, caches
INFRA = "#495057"  # hosting, CI, network
RED = "#C92A2A"  # failure path
GREY = "#868E96"
FILL = {OURS: "#E7F5FF", EXT: "#FFF4E6", DATA: "#EBFBEE", INFRA: "#F1F3F5", RED: "#FFF5F5"}

# AWS architecture icon colors (official categories)
AWS_COMPUTE = "#ED7100"
AWS_DB = "#C925D1"
AWS_STORAGE = "#7AA116"
AWS_NET = "#8C4FFF"
AWS_SEC = "#DD344C"
AWS_MGMT = "#E7157B"
AWS_APP = "#E7157B"


class Page:
    def __init__(self, key, name, w=1500, h=900):
        self.key, self.name, self.w, self.h = key, name, w, h
        self.cells, self.n = [], 1

    def id(self):
        self.n += 1
        return f"{self.key}{self.n}"

    def add(
        self, style, value="", x=0, y=0, w=120, h=60, parent="1", edge=False, src=None, tgt=None, points=None
    ):
        cid = self.id()
        a = f'id="{cid}" value="{escape(value, {chr(34): "&quot;"})}" style="{style}" parent="{parent}"'
        if edge:
            a += ' edge="1"' + (f' source="{src}"' if src else "") + (f' target="{tgt}"' if tgt else "")
            pts = ""
            if points:
                pts = (
                    '<Array as="points">'
                    + "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in points)
                    + "</Array>"
                )
            geo = f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry>'
        else:
            a += ' vertex="1"'
            geo = f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/>'
        self.cells.append(f"<mxCell {a}>{geo}</mxCell>")
        return cid

    def title(self, text, sub=""):
        self.add(
            "text;html=1;fontSize=20;fontStyle=1;align=left;verticalAlign=middle;", text, 40, 16, 1000, 32
        )
        if sub:
            self.add(
                "text;html=1;fontSize=12;fontColor=#495057;align=left;verticalAlign=middle;",
                sub,
                40,
                46,
                1300,
                22,
            )

    def box(self, label, x, y, w, h, color, bold=False, size=12):
        return self.add(
            f"rounded=1;arcSize=8;html=1;whiteSpace=wrap;fillColor={FILL.get(color, '#FFFFFF')};strokeColor={color};"
            f"strokeWidth=1.5;fontSize={size};{'fontStyle=1;' if bold else ''}",
            label,
            x,
            y,
            w,
            h,
        )

    def db(self, label, x, y, w=120, h=74, color=DATA):
        return self.add(
            f"shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;html=1;whiteSpace=wrap;fillColor={FILL[color]};"
            f"strokeColor={color};strokeWidth=1.5;fontSize=11;",
            label,
            x,
            y,
            w,
            h,
        )

    def queue(self, label, x, y, w=150, h=48):
        return self.add(
            f"shape=mxgraph.basic.layered_rect;dx=8;html=1;whiteSpace=wrap;fillColor={FILL[DATA]};strokeColor={DATA};"
            "strokeWidth=1.5;fontSize=11;",
            label,
            x,
            y,
            w,
            h,
        )

    def redis(self, label, x, y, size=54):
        # Official Redis logo shape from the draw.io "mscae" / "cisco" set is not stable; use the AWS ElastiCache icon.
        return self.aws("elasticache_for_redis", label, x, y, AWS_DB, size)

    def group(self, label, x, y, w, h, color, dashed=True):
        return self.add(
            f"rounded=1;arcSize=3;html=1;fillColor=none;{'dashed=1;' if dashed else ''}strokeColor={color};strokeWidth=2;"
            f"verticalAlign=top;align=left;spacingLeft=10;spacingTop=4;fontStyle=1;fontColor={color};fontSize=12;",
            label,
            x,
            y,
            w,
            h,
        )

    def aws_group(self, kind, label, x, y, w, h, stroke, dashed=False):
        icons = {
            "cloud": "group_aws_cloud_alt",
            "region": "group_region",
            "vpc": "group_vpc2",
            "public": "group_security_group",
            "private": "group_security_group",
            "az": None,
        }
        icon = icons.get(kind)
        style = (
            f"points=[];outlineConnect=0;html=1;whiteSpace=wrap;fontSize=12;fontStyle=1;container=1;collapsible=0;"
            f"recursiveResize=0;shape=mxgraph.aws4.group;grIcon=mxgraph.aws4.{icon};strokeColor={stroke};fillColor=none;"
            f"verticalAlign=top;align=left;spacingLeft=30;fontColor={stroke};{'dashed=1;' if dashed else 'dashed=0;'}"
            if icon
            else f"rounded=0;html=1;fillColor=none;dashed=1;strokeColor={stroke};verticalAlign=top;align=center;fontColor={stroke};fontSize=12;fontStyle=1;"
        )
        return self.add(style, label, x, y, w, h)

    def aws(self, res, label, x, y, color, size=54):
        return self.add(
            f"sketch=0;outlineConnect=0;fontColor=#232F3E;gradientColor=none;fillColor={color};strokeColor=#ffffff;dashed=0;"
            f"verticalLabelPosition=bottom;verticalAlign=top;align=center;html=1;fontSize=11;fontStyle=0;aspect=fixed;"
            f"shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.{res};labelBackgroundColor=#FFFFFF;",
            label,
            x,
            y,
            size,
            size,
        )

    def person(self, label, x, y):
        return self.add(
            "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fontSize=12;"
            "strokeColor=#343A40;fillColor=#FFFFFF;",
            label,
            x,
            y,
            30,
            56,
        )

    def arrow(self, s, t, label="", color=GREY, dashed=False, points=None, both=False):
        return self.add(
            f"edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;strokeColor={color};strokeWidth=1.5;"
            f"fontSize=10;labelBackgroundColor=#FFFFFF;{'dashed=1;' if dashed else ''}{'startArrow=block;startFill=1;' if both else ''}",
            label,
            edge=True,
            src=s,
            tgt=t,
            points=points,
        )

    def line(self, s, t, label=""):
        return self.add(
            f"endArrow=none;html=1;strokeColor={GREY};fontSize=10;labelBackgroundColor=#FFFFFF;",
            label,
            edge=True,
            src=s,
            tgt=t,
        )

    def text(self, label, x, y, w=300, h=24, size=11, bold=False, color="#212529", align="left"):
        return self.add(
            f"text;html=1;whiteSpace=wrap;align={align};verticalAlign=middle;fontSize={size};fontColor={color};"
            f"{'fontStyle=1;' if bold else ''}",
            label,
            x,
            y,
            w,
            h,
        )

    def legend(self, x, y):
        self.text("Legend", x, y, 120, 20, 12, True)
        for i, (c, t) in enumerate(
            [
                (OURS, "Built in this repo"),
                (EXT, "Outside system / user tool"),
                (DATA, "Data store / queue / cache"),
                (INFRA, "Hosting / CI / network"),
                (RED, "Failure path"),
            ]
        ):
            self.add(
                f"rounded=1;html=1;fillColor={FILL[c]};strokeColor={c};strokeWidth=1.5;",
                "",
                x,
                y + 26 + i * 22,
                16,
                14,
            )
            self.text(t, x + 24, y + 21 + i * 22, 190, 22, 11)

    def table(self, title, fields, x, y, color=DATA, w=240):
        h = 26 + 16 * len(fields)
        cid = self.add(
            f"swimlane;fontStyle=1;startSize=26;fillColor={FILL.get(color, '#fff')};strokeColor={color};html=1;fontSize=12;",
            title,
            x,
            y,
            w,
            h,
        )
        self.add(
            "text;html=1;align=left;verticalAlign=top;spacingLeft=6;fontSize=10;whiteSpace=wrap;",
            "<br>".join(fields),
            0,
            26,
            w,
            h - 26,
            parent=cid,
        )
        return cid

    def az(self, path, label, x, y, size=50):
        return self.add(
            f"image;aspect=fixed;html=1;points=[];align=center;fontSize=11;image=img/lib/azure2/{path}.svg;"
            "verticalLabelPosition=bottom;verticalAlign=top;labelBackgroundColor=#FFFFFF;",
            label,
            x,
            y,
            size,
            size,
        )

    def phone(self, label, x, y, color=OURS):
        return self.add(
            f"shape=mxgraph.android.phone2;strokeWidth=2;html=1;fillColor={FILL[color]};strokeColor={color};"
            "verticalLabelPosition=bottom;verticalAlign=top;fontSize=11;whiteSpace=wrap;",
            label,
            x,
            y,
            50,
            90,
        )

    def state(self, label, x, y, color=OURS, w=150, h=50):
        return self.add(
            f"rounded=1;arcSize=30;html=1;whiteSpace=wrap;fillColor={FILL[color]};strokeColor={color};fontSize=11;",
            label,
            x,
            y,
            w,
            h,
        )

    def dot(self, x, y):
        return self.add("ellipse;html=1;fillColor=#212529;strokeColor=none;", "", x, y, 20, 20)

    def xml(self):
        edges = [c for c in self.cells if 'edge="1"' in c]
        others = [c for c in self.cells if 'edge="1"' not in c]
        body = '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(edges + others)
        return (
            f'<diagram id="{self.key}" name="{escape(self.name)}"><mxGraphModel dx="{self.w}" dy="{self.h}" grid="1" gridSize="10" '
            f'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.w}" '
            f'pageHeight="{self.h}" math="0" shadow="0"><root>{body}</root></mxGraphModel></diagram>'
        )


pages = []


def msg(p, xs, a, b, label, y, color="#212529"):
    p.add(
        f"endArrow=block;endFill=1;html=1;strokeColor={color};fontSize=10;labelBackgroundColor=#FFFFFF;verticalAlign=bottom;fontColor={color};",
        label,
        edge=True,
    )
    p.cells[-1] = p.cells[-1].replace(
        '<mxGeometry relative="1" as="geometry"></mxGeometry>',
        f'<mxGeometry relative="1" as="geometry"><mxPoint x="{xs[a]}" y="{y}" as="sourcePoint"/><mxPoint x="{xs[b]}" y="{y}" as="targetPoint"/></mxGeometry>'
        if a != b
        # A call to itself: a short loop to the right of the lifeline.
        else f'<mxGeometry relative="1" as="geometry"><mxPoint x="{xs[a]}" y="{y - 8}" as="sourcePoint"/><mxPoint x="{xs[a]}" y="{y + 8}" as="targetPoint"/>'
        f'<Array as="points"><mxPoint x="{xs[a] + 40}" y="{y - 8}"/><mxPoint x="{xs[a] + 40}" y="{y + 8}"/></Array></mxGeometry>',
    )


def lifelines(p, cols, top=90, gap=270, x0=60, height=780):
    xs = []
    for i, (n, c) in enumerate(cols):
        x = x0 + i * gap
        xs.append(x + 90)
        p.box(f"<b>{n}</b>", x, top, 180, 40, c)
        p.add(
            f"line;strokeWidth=1;direction=south;html=1;dashed=1;strokeColor={GREY};",
            "",
            x + 89,
            top + 40,
            2,
            height,
        )
    return xs


# ---------- 1. Context ----------
p = Page("ctx", "1 System context", 1400, 700)
p.title("System context", "Company agents over company documents, per-user access, scores and team budgets")
emp = p.person("Employee", 80, 260)
adm = p.person("Platform admin", 80, 470)
sys_ = p.box(
    "<b>Kestrel agent platform</b><br>chat, agents, tool servers,<br>gateway, evals",
    500,
    290,
    260,
    110,
    OURS,
    size=13,
)
idp = p.box("Identity provider<br>(Entra ID; dev issuer in the lab)", 1000, 120, 240, 60, EXT)
llm = p.box("Model provider<br>(Claude via gateway; local Ollama in the lab)", 1000, 270, 240, 60, EXT)
lf = p.box("Langfuse<br>(traces, scores)", 1000, 420, 240, 60, EXT)
src = p.box("Company documents<br>(policy, HR, finance, engineering, sales)", 1000, 560, 240, 60, EXT)
p.arrow(emp, sys_, "asks questions, opens IT tickets")
p.arrow(adm, sys_, "budgets, quality, audit")
p.arrow(sys_, idp, "verifies sign-in (groups, team)")
p.arrow(sys_, llm, "every model call, per-team key")
p.arrow(sys_, lf, "traces and per-answer scores")
p.arrow(src, sys_, "ingested with access groups")
pages.append(p)

# ---------- 2. Containers ----------
p = Page("cont", "2 Containers", 1500, 860)
p.title(
    "Containers",
    "The agent never reads data directly: every tool call carries a token exchanged for that one server",
)
u = p.person("Employee", 30, 300)
web = p.box("<b>Web</b><br>Next.js 16<br>chat, admin", 140, 290, 150, 80, OURS)
api = p.box(
    "<b>Agent API</b><br>FastAPI + LangGraph<br>guards, planner, answer,<br>token exchange, audit",
    380,
    270,
    220,
    120,
    OURS,
)
docs = p.box("<b>mcp-docs</b><br>hybrid search; embeds the<br>query via the gateway", 760, 140, 200, 70, OURS)
dirx = p.box("<b>mcp-directory</b><br>people lookup", 760, 300, 180, 60, OURS)
tik = p.box("<b>mcp-tickets</b><br>IT tickets (idempotent)", 760, 450, 180, 60, OURS)
pg = p.db("PostgreSQL 17<br>pgvector + RLS", 1120, 280, 160, 100)
gw = p.box("<b>LiteLLM gateway</b><br>team keys, budgets,<br>spend, retries", 380, 560, 220, 80, EXT)
mdl = p.box("Models: qwen3.5, qwen3-embedding (lab)<br>Claude (production)", 760, 570, 260, 60, EXT)
gwdb = p.db("gateway DB", 420, 720, 140, 70)
lf = p.box("<b>Langfuse v3</b><br>web, worker, ClickHouse,<br>Redis, S3", 100, 560, 200, 80, EXT)
pfoo = p.box("promptfoo<br>(offline evals, CI)", 140, 120, 150, 60, INFRA)
p.arrow(u, web, "")
p.arrow(web, api, "user token")
p.arrow(api, docs, "MCP, token aud=mcp-docs", color=OURS, points=[(680, 300), (680, 180)])
p.arrow(api, dirx, "aud=mcp-directory", color=OURS)
p.arrow(api, tik, "aud=mcp-tickets", color=OURS, points=[(680, 360), (680, 480)])
p.arrow(docs, pg, "SET app.groups; RLS", color=DATA, points=[(1200, 180)])
p.arrow(dirx, pg, "", color=DATA)
p.arrow(tik, pg, "", color=DATA, points=[(1200, 480)])
p.arrow(api, gw, "plan, answer, judge")
p.arrow(gw, mdl, "")
p.arrow(gw, gwdb, "spend", color=DATA)
p.arrow(api, lf, "traces, scores", dashed=True, points=[(420, 470), (200, 470)])
p.arrow(pfoo, api, "30 cases", dashed=True, points=[(215, 230), (330, 230), (330, 300)])
p.arrow(api, pg, "answer_audit", color=DATA, points=[(490, 100), (1200, 100)])
pages.append(p)

# ---------- 3. Deployment (Azure) ----------
p = Page("dep", "3 Deployment", 1500, 820)
p.title(
    "Deployment on Azure",
    "deploy/terraform: Container Apps in a VNet, private Postgres, secrets in Key Vault via managed identity",
)
p.group("Azure: West Europe, resource group rg-kestrel-agents", 30, 90, 1100, 700, INFRA, dashed=False)
p.group("VNet 10.40.0.0/16", 60, 130, 760, 620, "#0078D4")
p.group("Container Apps environment (snet-apps, zone redundant)", 90, 170, 700, 380, "#0078D4")
p.az("other/Worker_Container_App", "api (external, 2-20)", 130, 230)
p.az("other/Worker_Container_App", "mcp-docs (internal)", 300, 230)
p.az("other/Worker_Container_App", "mcp-directory (internal)", 450, 230)
p.az("other/Worker_Container_App", "mcp-tickets (internal)", 620, 230)
p.az("other/Worker_Container_App", "litellm (internal, 2-10)", 300, 390)
p.az("other/Container_App_Environments", "environment", 620, 390)
p.group("snet-db (delegated)", 90, 590, 300, 140, DATA)
p.az(
    "databases/Azure_Database_PostgreSQL_Server",
    "PostgreSQL Flexible 17<br>zone-redundant HA, no public access",
    200,
    620,
)
p.az("security/Key_Vaults", "Key Vault (RBAC)", 900, 160)
p.az("identity/Managed_Identities", "user-assigned identity", 900, 290)
p.az("containers/Container_Registries", "ACR", 900, 420)
p.az("analytics/Log_Analytics_Workspaces", "Log Analytics", 900, 560)
p.az("networking/DNS_Zones", "private DNS (postgres)", 500, 640)
p.box("Langfuse Cloud EU", 1200, 250, 180, 50, EXT)
p.box("Anthropic API", 1200, 400, 180, 50, EXT)
p.box("Entra ID", 1200, 120, 180, 50, EXT)
p.box("GitHub Actions<br>tests, promptfoo, build, push", 1200, 560, 200, 60, INFRA)
pages.append(p)

# ---------- 4. Data flow ----------
p = Page("df", "4 Data flow", 1600, 700)
p.title(
    "Data flow",
    "Ingest once per change (idempotent by content hash); every question is answered, audited, then scored",
)
d = p.box("Markdown docs<br>front matter: groups, owner", 40, 120, 190, 60, EXT)
ch = p.box("chunk by section<br>(tables kept whole)", 290, 120, 160, 60, OURS)
em = p.box("embed via gateway<br>(platform team key)", 510, 120, 170, 60, OURS)
pg = p.db("documents + chunks<br>allowed_groups", 760, 110, 160, 80)
q = p.box("question", 40, 380, 120, 50, EXT)
g1 = p.box("guard in<br>injection, credentials,<br>redact card/IBAN/ID", 200, 360, 170, 90, OURS)
pl = p.box("plan (JSON)", 420, 380, 120, 50, OURS)
rt = p.box("search as user's groups<br>(RLS), clean passages", 590, 360, 190, 90, OURS)
an = p.box("answer with [slug]<br>citations", 830, 380, 160, 50, OURS)
g2 = p.box("guard out<br>drop unknown citations", 1040, 370, 160, 70, OURS)
au = p.db("answer_audit", 1260, 360, 130, 80)
sc = p.box("async scores<br>citations, groundedness,<br>relevance (judge)", 1040, 540, 180, 80, OURS)
lf = p.box("Langfuse scores", 1300, 560, 150, 50, EXT)
p.arrow(d, ch, "")
p.arrow(ch, em, "")
p.arrow(em, pg, "", color=DATA)
p.arrow(q, g1, "")
p.arrow(g1, pl, "")
p.arrow(pl, rt, "")
p.arrow(pg, rt, "filtered rows only", color=DATA)
p.arrow(rt, an, "")
p.arrow(an, g2, "")
p.arrow(g2, au, "", color=DATA)
p.arrow(g2, sc, "after reply")
p.arrow(sc, au, "update", color=DATA)
p.arrow(sc, lf, "")
pages.append(p)

# ---------- 5. Sequence ----------
p = Page("seq", "5 Sequence", 1900, 940)
p.title("Sequence: one question, with failure paths")
xs = lifelines(
    p,
    [
        ("Employee", EXT),
        ("Agent API", OURS),
        ("LiteLLM", EXT),
        ("mcp-docs", OURS),
        ("PostgreSQL", DATA),
        ("Langfuse", EXT),
    ],
    gap=300,
    height=800,
)
y = 160
for a, b, label in [
    (0, 1, "POST /chat (user token)"),
    (1, 1, "guard in: no injection"),
    (1, 2, "plan (team key)"),
    (2, 1, "JSON plan + cost"),
    (1, 1, "exchange: 2-min token, aud=mcp-docs, act=agent"),
    (1, 3, "search_documents(query)"),
    (3, 3, "verify token: aud, act, signature"),
    (3, 2, "embed query (user's team)"),
    (3, 4, "SET app.groups; hybrid query"),
    (4, 3, "rows the user may read"),
    (3, 1, "passages"),
    (1, 2, "answer with citations"),
    (1, 0, "answer, citations, cost"),
    (1, 5, "trace"),
    (1, 2, "judge (after reply)"),
    (1, 5, "scores"),
]:
    msg(p, xs, a, b, label, y)
    y += 38
y += 10
p.text("<b>Failure paths</b>", 60, y, 300, 24, color=RED)
for a, b, label in [
    (2, 1, "team budget spent: 422 budget_exceeded"),
    (1, 0, "402 'team budget used up', audited"),
    (3, 1, "wrong or user token: 401"),
    (1, 0, "injection: blocked before any model call"),
]:
    y += 34
    msg(p, xs, a, b, label, y, RED)
pages.append(p)

# ---------- 6. Use cases ----------
p = Page("uc", "6 Use cases", 1300, 700)
p.title("Use cases")
e = p.person("Employee", 80, 200)
a = p.person("Platform admin", 80, 470)
s = p.person("Security reviewer", 1150, 330)
p.group("Kestrel agent platform", 300, 90, 700, 580, OURS)
ucs = {}
for i, (k, label) in enumerate(
    [
        ("ask", "Ask a policy question"),
        ("cite", "See sources and scores"),
        ("people", "Find a colleague"),
        ("ticket", "Open an IT ticket"),
        ("budget", "Set team budgets"),
        ("quality", "Review answer quality"),
        ("audit", "Audit who asked what"),
        ("evals", "Run offline evals"),
    ]
):
    ucs[k] = p.add(
        "ellipse;whiteSpace=wrap;html=1;fillColor=#E7F5FF;strokeColor=#1971C2;fontSize=12;",
        label,
        420 + (i % 2) * 260,
        130 + (i // 2) * 130,
        220,
        60,
    )
for k in ("ask", "cite", "people", "ticket"):
    p.line(e, ucs[k])
for k in ("budget", "quality", "evals"):
    p.line(a, ucs[k])
p.line(s, ucs["audit"])
p.line(s, ucs["quality"])
pages.append(p)

# ---------- 7. Modules ----------
p = Page("mod", "7 Modules", 1400, 760)
p.title(
    "Modules (agentplatform package)",
    "Arrows: imports. Tool servers do not import the agent; the agent reaches them only over MCP",
)
m = {}
for k, label, x, y, c in [
    ("api", "api.py<br>HTTP, audit", 560, 100, OURS),
    ("agent", "agent.py<br>LangGraph graph", 360, 260, OURS),
    ("evals", "evals.py<br>scores", 760, 260, OURS),
    ("guards", "guards.py", 160, 420, OURS),
    ("tools", "tools.py<br>MCP client", 360, 420, OURS),
    ("gateway", "gateway.py<br>LiteLLM client", 600, 420, OURS),
    ("tracing", "tracing.py", 840, 420, OURS),
    ("identity", "identity.py<br>issuer, exchange", 360, 580, OURS),
    ("db", "db.py<br>as_groups()", 1050, 580, DATA),
    ("config", "config.py", 760, 600, INFRA),
    ("mcp", "mcp_servers/<br>docs, directory, tickets", 1050, 300, OURS),
    ("ingest", "ingest.py", 1050, 440, OURS),
]:
    m[k] = p.box(label, x, y, 170, 60, c)
for a_, b_ in [
    ("api", "agent"),
    ("api", "evals"),
    ("api", "identity"),
    ("api", "tracing"),
    ("agent", "guards"),
    ("agent", "tools"),
    ("agent", "gateway"),
    ("agent", "tracing"),
    ("evals", "gateway"),
    ("tools", "identity"),
    ("mcp", "db"),
    ("mcp", "gateway"),
    ("mcp", "identity"),
    ("ingest", "gateway"),
    ("api", "db"),
]:
    p.arrow(m[a_], m[b_], "")
pages.append(p)

# ---------- 8. Data model ----------
p = Page("erd", "8 Data model", 1500, 760)
p.title(
    "Data model",
    "RLS: documents and chunks by allowed_groups && current_groups(); tickets by created_by = app.user",
)
p.table(
    "documents (RLS)",
    [
        "id uuid PK",
        "slug text UNIQUE",
        "title, owner",
        "allowed_groups text[] (GIN)",
        "content_hash",
        "updated_at",
    ],
    60,
    100,
)
p.table(
    "chunks (RLS)",
    [
        "id bigserial PK",
        "document_id FK cascade",
        "ord int",
        "heading, content",
        "embedding vector(1024) HNSW",
        "tsv tsvector GIN",
    ],
    380,
    100,
)
p.table(
    "people", ["id int PK", "name, email UNIQUE", "department, title, office", "manager_id FK self"], 700, 100
)
p.table(
    "tickets (RLS)",
    [
        "id bigserial PK",
        "created_by",
        "category CHECK",
        "title CHECK 5-120",
        "status CHECK",
        "idempotency_key UNIQUE",
    ],
    1020,
    100,
)
p.table(
    "answer_audit",
    [
        "id bigserial PK",
        "trace_id UNIQUE",
        "user_id, team",
        "question_hash",
        "outcome CHECK",
        "groundedness, relevance",
        "citation_ok, cost_usd",
        "latency_ms, cited_docs",
    ],
    380,
    400,
)
p.table(
    "gateway (LiteLLM DB)",
    ["teams: alias, max_budget, period", "keys: team_id, alias", "spend logs per call"],
    1020,
    420,
    color=EXT,
)
p.text("documents 1 : n chunks; people n : 1 manager; no answer text stored for audit", 60, 700, 700)
pages.append(p)

# ---------- 9. State machines ----------
p = Page("st", "9 State machines", 1400, 640)
p.title("State machines", "An answer's outcome, and a team's budget over its 30-day period")
s0 = p.dot(40, 165)
rc = p.state("received", 90, 150)
bl = p.state("blocked", 300, 60, RED)
pl = p.state("planned", 300, 150)
ans = p.state("answered", 520, 110, DATA)
rf = p.state("not found", 520, 200)
ob = p.state("over budget (402)", 300, 260, RED)
sc = p.state("scored", 760, 150, DATA)
p.arrow(s0, rc, "")
p.arrow(rc, bl, "guard in")
p.arrow(rc, pl, "")
p.arrow(pl, ans, "")
p.arrow(pl, rf, "no passages")
p.arrow(pl, ob, "gateway refuses", color=RED)
p.arrow(ans, sc, "judge")
p.arrow(rf, sc, "citations")
t0 = p.dot(40, 465)
ok = p.state("within budget", 90, 450, DATA)
wn = p.state("over 80% (amber)", 330, 450)
ex = p.state("spent: calls refused", 570, 450, RED)
p.arrow(t0, ok, "")
p.arrow(ok, wn, "spend")
p.arrow(wn, ex, "spend >= max")
p.arrow(ex, ok, "period resets (30 d) or budget raised", dashed=True, points=[(645, 560), (165, 560)])
pages.append(p)

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(
    '<mxfile host="generate_diagrams.py">' + "".join(pg.xml() for pg in pages) + "</mxfile>\n",
    encoding="utf-8",
)
print(f"{OUT}: {len(pages)} pages")
