"""Sinh docs/kien_truc_he_thong.html từ docs/kien_truc_template.html.

Mũi tên tính từ cạnh hộp; trước khi ghi file, `check()` kiểm hình học của mọi hình và DỪNG nếu có lỗi:
nét không vuông góc, đầu/cuối không nằm trên cạnh hộp hoặc đi ngược hướng cạnh, nét xuyên qua hộp,
hai mũi tên chồng lên nhau hoặc cắt nhau, đoạn cuối quá ngắn cho đầu mũi tên, nhãn đè hộp/nhãn/nét khác,
chữ tràn hộp.

    python docs/kien_truc_gen.py
"""
import html, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
HEAD = 8                       # độ dài đầu mũi tên (px)
CW = {"t": 7.4, "s": 6.2, "c": 6.3, "h": 7.0}   # bề rộng ký tự ước lượng theo kiểu chữ (lấy dư)
STYLES = ("e", "ea", "ew", "ed")


class D:
    def __init__(self, w, h, label):
        self.w, self.h, self.label = w, h, label
        self.boxes, self.frames, self.parts, self.edges, self.labels, self.texts = {}, {}, [], [], [], []

    # ---------------------------------------------------------------- hình
    def box(self, k, x, y, w, h, title, *subs, cls="box"):
        self.boxes[k] = (x, y, w, h)
        self.parts.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/>')
        lines = [(title, "t")] + [(s, "s") for s in subs]
        y0 = y + h / 2 - (len(lines) - 1) * 9 + 4
        for i, (s, c) in enumerate(lines):
            self.parts.append(f'<text class="{c}" x="{x + w / 2}" y="{y0 + i * 18:.0f}" text-anchor="middle">{html.escape(s)}</text>')
            self.texts.append((k, s, c, w))

    def table(self, k, x, y, w, name, cols):
        """Bảng CSDL: tên + các cột (cột khóa bắt đầu bằng 'PK ' / 'FK ' được tô)."""
        h = 26 + 15 * len(cols) + 8
        self.boxes[k] = (x, y, w, h)
        self.parts.append(f'<rect class="box" x="{x}" y="{y}" width="{w}" height="{h}" rx="5"/>'
                          f'<line class="sep" x1="{x}" y1="{y + 24}" x2="{x + w}" y2="{y + 24}"/>'
                          f'<text class="tn" x="{x + 10}" y="{y + 17}">{html.escape(name)}</text>')
        self.texts.append((k, name, "h", w))
        for i, c in enumerate(cols):
            cls = "ck" if c[:3] in ("PK ", "FK ") else "cc"
            self.parts.append(f'<text class="{cls}" x="{x + 10}" y="{y + 40 + i * 15}">{html.escape(c)}</text>')
            self.texts.append((k, c, "c", w))
        return h

    def frame(self, k, x, y, w, h, title):
        self.frames[k] = (x, y, w, h)
        self.parts.append(f'<rect class="frame" x="{x}" y="{y}" width="{w}" height="{h}" rx="8"/>')
        self.parts.append(f'<text class="ft" x="{x + 16}" y="{y + 22}">{html.escape(title)}</text>')

    def _rect(self, k):
        return self.boxes.get(k) or self.frames[k]

    def pt(self, k, side, t=0.5):
        x, y, w, h = self._rect(k)
        return {"l": (x, y + h * t), "r": (x + w, y + h * t), "t": (x + w * t, y), "b": (x + w * t, y + h)}[side]

    def edge(self, a, sa, b, sb, label="", style="e", ta=0.5, tb=0.5, via=None, lab_at=None, lab_seg=None):
        p, q = self.pt(a, sa, ta), self.pt(b, sb, tb)
        pts = [p]
        if via:
            pts += via
        elif sa in "lr" and sb in "lr":
            mx = (p[0] + q[0]) / 2
            pts += [(mx, p[1]), (mx, q[1])] if abs(p[1] - q[1]) > 0.01 else []
        elif sa in "tb" and sb in "tb":
            my = (p[1] + q[1]) / 2
            pts += [(p[0], my), (q[0], my)] if abs(p[0] - q[0]) > 0.01 else []
        elif sa in "lr":
            pts.append((q[0], p[1]))
        else:
            pts.append((p[0], q[1]))
        pts.append(q)
        pts = [(round(x, 1), round(y, 1)) for x, y in pts]
        self.edges.append(dict(a=a, sa=sa, b=b, sb=sb, pts=pts, style=style, label=label))
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        self.parts.append(f'<path class="{style}" d="{d}" marker-end="url(#m-{style}-{self.label})"/>')
        if label:
            segs = list(zip(pts, pts[1:]))
            if lab_at:
                lx, ly = lab_at
            else:
                (x1, y1), (x2, y2) = segs[lab_seg] if lab_seg is not None else max(
                    segs, key=lambda s: abs(s[0][0] - s[1][0]) + abs(s[0][1] - s[1][1]))
                lx, ly = (x1 + x2) / 2, (y1 + y2) / 2
            w = len(label) * CW["s"] + 10
            self.labels.append(dict(x=lx, y=ly, w=w, text=label, style=style, edge=len(self.edges) - 1))

    def svg(self, aria):
        defs = "".join(
            f'<marker id="m-{s}-{self.label}" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="{HEAD}" markerHeight="{HEAD}" '
            f'markerUnits="userSpaceOnUse" orient="auto"><path class="mk-{s}" d="M0 0L10 5L0 10z"/></marker>' for s in STYLES)
        labs = "".join(
            f'<rect class="lb" x="{L["x"] - L["w"] / 2:.1f}" y="{L["y"] - 9:.1f}" width="{L["w"]:.1f}" height="17" rx="3"/>'
            f'<text class="lt-{L["style"]}" x="{L["x"]:.1f}" y="{L["y"] + 4:.1f}" text-anchor="middle">{html.escape(L["text"])}</text>'
            for L in self.labels)
        return (f'<svg viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{html.escape(aria)}"><defs>{defs}</defs>'
                + "".join(self.parts) + labs + "</svg>")

    # ---------------------------------------------------------------- kiểm tra
    def check(self):
        errs = []
        E = 0.5
        inside = lambda px, py, r, m=E: r[0] + m < px < r[0] + r[2] - m and r[1] + m < py < r[1] + r[3] - m
        out = {"l": (-1, 0), "r": (1, 0), "t": (0, -1), "b": (0, 1)}

        def seg_hits_rect(p, q, r):
            x1, x2 = sorted((p[0], q[0])); y1, y2 = sorted((p[1], q[1]))
            return x1 < r[0] + r[2] - E and x2 > r[0] + E and y1 < r[1] + r[3] - E and y2 > r[1] + E

        for i, e in enumerate(self.edges):
            name = f'{e["a"]}->{e["b"]}'
            pts, segs = e["pts"], list(zip(e["pts"], e["pts"][1:]))
            for p, q in segs:
                if abs(p[0] - q[0]) > 0.01 and abs(p[1] - q[1]) > 0.01:
                    errs.append(f"{name}: đoạn chéo {p}->{q}")
                if p == q:
                    errs.append(f"{name}: đoạn dài 0 tại {p}")
            # hướng: rời nguồn đi ra ngoài, vào đích từ ngoài vào
            (p0, p1), (pn1, pn) = segs[0], segs[-1]
            dx, dy = out[e["sa"]]
            if (p1[0] - p0[0]) * dx + (p1[1] - p0[1]) * dy <= 0:
                errs.append(f"{name}: rời cạnh {e['sa']} sai hướng")
            dx, dy = out[e["sb"]]
            if (pn[0] - pn1[0]) * -dx + (pn[1] - pn1[1]) * -dy <= 0:
                errs.append(f"{name}: vào cạnh {e['sb']} sai hướng")
            for p, q in segs[1:-1]:
                if 0 < abs(p[0] - q[0]) + abs(p[1] - q[1]) < 10:
                    errs.append(f"{name}: nấc gãy {abs(p[0] - q[0]) + abs(p[1] - q[1]):.0f}px tại {p}")
            if abs(pn[0] - pn1[0]) + abs(pn[1] - pn1[1]) < HEAD + 6:
                errs.append(f"{name}: đoạn cuối {abs(pn[0]-pn1[0]) + abs(pn[1]-pn1[1]):.0f}px, ngắn hơn đầu mũi tên")
            for k, r in self.boxes.items():
                for p, q in segs:
                    if seg_hits_rect(p, q, r):
                        errs.append(f"{name}: xuyên hộp {k}")
                        break
            for x, y in pts:
                if not (0 <= x <= self.w and 0 <= y <= self.h):
                    errs.append(f"{name}: điểm {x, y} ra ngoài viewBox")
        ends = {}
        for e in self.edges:
            ends.setdefault(e["pts"][-1], []).append(f'{e["a"]}->{e["b"]}')
        errs += [f"{' và '.join(v)}: cùng cắm vào điểm {k}" for k, v in ends.items() if len(v) > 1]
        # chồng / cắt giữa các mũi tên
        for i in range(len(self.edges)):
            for j in range(i + 1, len(self.edges)):
                A, B = self.edges[i], self.edges[j]
                for p, q in zip(A["pts"], A["pts"][1:]):
                    for r, s in zip(B["pts"], B["pts"][1:]):
                        hp, hr = abs(p[1] - q[1]) < .01, abs(r[1] - s[1]) < .01
                        if hp and hr and abs(p[1] - r[1]) < 3:
                            a1, a2 = sorted((p[0], q[0])); b1, b2 = sorted((r[0], s[0]))
                            if min(a2, b2) - max(a1, b2 and b1) > 1 and not (p == r and A["a"] == B["a"]):
                                errs.append(f'{A["a"]}->{A["b"]} và {B["a"]}->{B["b"]}: chồng ngang y={p[1]}')
                        elif not hp and not hr and abs(p[0] - r[0]) < 3:
                            a1, a2 = sorted((p[1], q[1])); b1, b2 = sorted((r[1], s[1]))
                            if min(a2, b2) - max(a1, b1) > 1 and not (p == r and A["a"] == B["a"]):
                                errs.append(f'{A["a"]}->{A["b"]} và {B["a"]}->{B["b"]}: chồng dọc x={p[0]}')
                        elif hp != hr:
                            h, v = ((p, q), (r, s)) if hp else ((r, s), (p, q))
                            hx1, hx2 = sorted((h[0][0], h[1][0])); vy1, vy2 = sorted((v[0][1], v[1][1]))
                            if hx1 + E < v[0][0] < hx2 - E and vy1 + E < h[0][1] < vy2 - E:
                                errs.append(f'{A["a"]}->{A["b"]} cắt {B["a"]}->{B["b"]} tại ({v[0][0]}, {h[0][1]})')
        # nhãn
        for i, L in enumerate(self.labels):
            r = (L["x"] - L["w"] / 2, L["y"] - 9, L["w"], 17)
            for k, b in self.boxes.items():
                if r[0] < b[0] + b[2] and r[0] + r[2] > b[0] and r[1] < b[1] + b[3] and r[1] + r[3] > b[1]:
                    errs.append(f'nhãn "{L["text"]}" đè hộp {k}')
            for j, M in enumerate(self.labels[i + 1:], i + 1):
                s = (M["x"] - M["w"] / 2, M["y"] - 9, M["w"], 17)
                if r[0] < s[0] + s[2] and r[0] + r[2] > s[0] and r[1] < s[1] + s[3] and r[1] + r[3] > s[1]:
                    errs.append(f'nhãn "{L["text"]}" đè nhãn "{M["text"]}"')
            for j, e in enumerate(self.edges):
                if j == L["edge"]:
                    continue
                for p, q in zip(e["pts"], e["pts"][1:]):
                    x1, x2 = sorted((p[0], q[0])); y1, y2 = sorted((p[1], q[1]))
                    if x1 < r[0] + r[2] and x2 > r[0] and y1 < r[1] + r[3] and y2 > r[1]:
                        errs.append(f'nhãn "{L["text"]}" đè nét {e["a"]}->{e["b"]}')
                        break
        for k, s, c, w in self.texts:
            need = len(s) * CW[c] + (20 if c in "ch" else 16)
            if need > w:
                errs.append(f'chữ "{s}" ({need:.0f}px) tràn hộp {k} ({w}px)')
        return [f"[{self.label}] {m}" for m in errs]


# ================================================================ Hình 1: hệ thống
d1 = D(1140, 740, "sys")
d1.box("prom", 280, 10, 210, 60, "Prometheus → Grafana", "monitoring/prometheus.yml")
d1.box("exp", 560, 10, 230, 60, "trace_exporter :9108", "monitoring/trace_exporter.py")
d1.box("trace", 880, 10, 240, 60, "TurnTracer", "runs/*.jsonl")
d1.box("hot", 20, 110, 200, 64, "Trang gọi (hotline)", "âm thanh · /api/call")
d1.box("ext", 20, 200, 200, 64, "Zalo OA · Facebook", "webhook")
d1.box("web", 20, 290, 200, 64, "Web: khách · nhân viên", "/ui · /customer · /staff")
d1.box("api", 280, 110, 210, 244, "FastAPI · api/app.py", "call_routes:", "ASR gipformer · TTS VieNeu", "channel_routes: webhook", "customer/staff/incident", "routes: chat · /metrics")
d1.box("pipe", 560, 110, 230, 160, "Harness pipeline", "RequestNormalizer", "IdentityResolver", "CallBriefBuilder", "HarnessOrchestrator", cls="hot")
d1.box("llm", 880, 150, 240, 64, "OpenAI API", "LLM_MODEL · src/llm/client.py")
d1.box("portal", 280, 420, 210, 64, "CustomerPortalStore", "api/customer_store.py")
d1.box("gw", 530, 420, 200, 64, "MCPToolGateway", "stdio · 1 tiến trình / server")
d1.box("rm", 780, 420, 200, 64, "RemoteMemoryService", "src/memory/remote.py")
d1.box("cat", 420, 540, 200, 64, "mcp-catalog", "catalog · inventory · pricing")
d1.box("crm", 650, 540, 200, 64, "mcp-crm", "order · callback · handoff")
d1.box("mem", 880, 540, 200, 64, "mcp-memory", "MemoryService")
d1.box("btc", 420, 650, 430, 56, "BTC-Data-Vong1-TEAMS/catalog/*.json", "đọc qua eval/mock_tools.py (đơn giữ trong RAM)")
d1.box("db", 880, 650, 240, 56, "SQLite data/team4shop.db", "bảng portal + bảng bộ nhớ")
d1.edge("hot", "r", "api", "l", tb=(142 - 110) / 244)
d1.edge("ext", "r", "api", "l", tb=(232 - 110) / 244)
d1.edge("web", "r", "api", "l", tb=(322 - 110) / 244)
d1.edge("api", "r", "pipe", "l", "lượt", tb=0.4, ta=(174 - 110) / 244)
d1.edge("pipe", "r", "trace", "b", "trace.log", ta=0.1)
d1.edge("pipe", "r", "llm", "l", "suy luận", "ea", ta=(182 - 110) / 160)
d1.edge("trace", "l", "exp", "r", "đọc file")
d1.edge("exp", "l", "prom", "r", "scrape")
d1.edge("api", "t", "prom", "b", "/metrics")
d1.edge("api", "b", "portal", "t", "tài khoản · hội thoại")
d1.edge("pipe", "b", "gw", "t", "gọi tool", "ea", ta=(630 - 560) / 230)
d1.edge("pipe", "b", "rm", "t", "bộ nhớ", "ea", ta=(760 - 560) / 230, tb=0.2)
d1.edge("gw", "b", "cat", "t", "", "ea", ta=0.3)
d1.edge("gw", "b", "crm", "t", "", "ea", ta=0.7)
d1.edge("rm", "b", "mem", "t", "MCP stdio", "ea", ta=0.8, tb=0.2)
d1.edge("cat", "b", "btc", "t", tb=(520 - 420) / 430)
d1.edge("crm", "b", "btc", "t", tb=(750 - 420) / 430)
d1.edge("mem", "b", "db", "t", "bảng bộ nhớ", tb=(980 - 880) / 240)
d1.edge("portal", "b", "db", "b", "bảng portal", via=[(385, 725), (1060, 725)], tb=0.75, lab_at=(700, 725))

# ================================================================ Hình 2: một lượt
d2 = D(1260, 600, "turn")
d2.box("n", 40, 20, 220, 64, "① RequestNormalizer", "ITN · thực thể · token PII")
d2.box("i", 310, 20, 240, 64, "② IdentityResolver", "crm.get_customer · identity_links")
d2.box("b", 610, 20, 220, 64, "③ CallBriefBuilder", "profile · episode · order.status")
d2.edge("n", "r", "i", "l")
d2.edge("i", "r", "b", "l")
d2.frame("F", 20, 120, 1220, 300, "④ HarnessOrchestrator.process_turn")
d2.edge("b", "b", "F", "t", "brief", tb=(720 - 20) / 1220)
X = [40, 300, 560, 820, 1080]
d2.box("pre", X[0], 190, 180, 80, "Tra sẵn bằng code", "inventory.check biến thể", "prefetch_policy")
d2.box("llm", X[1], 190, 180, 80, "LLM chính", "function calling", "enum SKU động")
d2.box("ex", X[2], 190, 180, 80, "Thực thi tool", "phân giải SKU · cache ghi", "MCPToolGateway")
d2.box("ap", X[3], 190, 180, 80, "Luật hành động", "LLM gán nhãn + trích dẫn", "action_policy.json", cls="gate")
d2.box("mcp", X[4], 190, 150, 210, "mcp-catalog", "mcp-crm")
d2.box("rd", X[0], 320, 180, 80, "Bộ đọc lời khách", "read_reply: LLM +", "trích nguyên văn")
d2.box("drv", X[1], 320, 180, 80, "Code điều khiển gate", "_order_driver", "_maybe_open_gate", cls="gate")
d2.box("og", X[2], 320, 180, 80, "Order gate", "checklist + chờ đồng ý", "_gate_order_create", cls="gate")
d2.edge("pre", "r", "llm", "l", "vào prompt")
d2.edge("llm", "r", "ex", "l", "tool call")
d2.edge("ex", "r", "ap", "l", "handoff", "ew")
d2.edge("ap", "r", "mcp", "l", "allow", "ew", tb=(230 - 190) / 210)
d2.edge("ex", "b", "og", "t", "order.create", "ew", ta=0.3, tb=0.3)
d2.edge("og", "r", "mcp", "l", "đủ checklist + đồng ý", "ew", tb=(360 - 190) / 210)
d2.edge("ex", "b", "mcp", "l", "tool đọc · order.update · callback", ta=0.8, via=[(704, 295)], tb=(295 - 190) / 210)
d2.edge("mcp", "t", "llm", "t", "kết quả tool → LLM (lặp tới khi trả lời)", via=[(1155, 160), (390, 160)])
d2.edge("rd", "r", "drv", "l", "khách chốt", "ew")
d2.edge("drv", "t", "llm", "b", "_GateTakeover", "ew")
d2.edge("drv", "r", "og", "l", "", "ew")
Y3 = 480
for k, x, t, s in (("g", 40, "Guardrail.check", "giá · phí · PII · lời hứa"), ("en", 285, "enforce_reply", "câu chờ của order gate"),
                   ("cp", 530, "CRITIC + PAL", "luật an toàn · tổng tiền"), ("rq", 775, "Reask · xác nhận slot", "ensure_identity_question"),
                   ("cm", 1020, "⑤ Trace + commit", "chờ SPEC_GATE → commit_turn")):
    d2.box(k, x, Y3, 200 if k != "cm" else 210, 72, t, s)
d2.edge("F", "b", "g", "t", "bản nháp", ta=(140 - 20) / 1220)
for a, b in (("g", "en"), ("en", "cp"), ("cp", "rq"), ("rq", "cm")):
    d2.edge(a, "r", b, "l")

# ================================================================ Hình 3: bộ nhớ
d3 = D(1140, 800, "mem")
d3.box("cb", 20, 30, 230, 72, "CallBriefBuilder", "đọc profile · episode · kênh")
d3.box("core", 20, 140, 230, 72, "HarnessCore (pipeline)", "begin_turn · abort · định danh")
d3.box("or", 20, 250, 230, 72, "HarnessOrchestrator", "working · fact · episode · commit")
d3.box("rm", 320, 140, 200, 72, "RemoteMemoryService", "caller = tên thành phần")
d3.box("ms", 590, 110, 200, 132, "mcp-memory", "kiểm quyền theo caller", "6 tool cao + tool thấp", "gom ghi theo lượt", cls="hot")
d3.box("wk", 860, 20, 260, 64, "Working · working_sessions", "SESS-<khách>-<ngày>")
d3.box("ep", 860, 100, 260, 64, "Episodic · episodic_records", "1 episode / cuộc gọi")
d3.box("pf", 860, 180, 260, 64, "Profile · customer_profiles", "TTL khi đọc · superseded · nguồn")
d3.box("id", 860, 260, 260, 64, "identity_links", "băm liên lạc → khách chủ")
d3.box("kb", 860, 340, 260, 90, "Semantic KB (RAM)", "policy/*.md + data/kb_supplement", "có GPU: Qwen3-Reranker", "không GPU: router LLM + TF-IDF")
d3.edge("cb", "r", "rm", "l", "đọc", tb=0.25)
d3.edge("core", "r", "rm", "l", "giao dịch", tb=0.5)
d3.edge("or", "r", "rm", "l", "ghi", tb=0.75)
d3.edge("rm", "r", "ms", "l", "MCP stdio", "ea", tb=(176 - 110) / 132)
for k, t, xv in (("wk", 0.1, 815), ("ep", 0.3, 830), ("pf", 0.5, 845), ("id", 0.7, 830), ("kb", 0.9, 815)):
    sy, ty = d3.pt("ms", "r", t)[1], d3.pt(k, "l")[1]
    d3.edge("ms", "r", k, "l", "", "ea", ta=t, via=[(xv, sy), (xv, ty)])
d3.box("ex1", 20, 380, 230, 64, "Trích slot dễ (regex)", "mỗi lượt · extract_easy_slots")
d3.box("ex2", 320, 380, 230, 64, "finalize_call (LLM)", "end · handoff · timeout")
d3.edge("ex1", "t", "or", "b")
d3.edge("ex2", "t", "or", "b", "slot khó + episode", tb=0.8, via=[(435, 350), (204, 350)])
# vòng cải tiến
d3.box("tr", 20, 600, 220, 64, "Trace JSONL", "runs/ · bộ chấm")
d3.box("kgc", 330, 600, 220, 64, "knowledge_gap.py collect", "→ data/knowledge_gaps.json")
d3.box("tl", 20, 500, 220, 64, "conversation_tool_logs", "team4shop.db (portal)")
d3.box("scan", 330, 500, 220, 64, "Incident: scan-gaps", "→ conversation_knowledge_gaps")
d3.box("rev", 630, 540, 200, 84, "Nhân viên duyệt", "CLI apply hoặc", "/api/incidents/.../apply", cls="gate")
d3.box("sup", 900, 540, 220, 84, "knowledge_gap.apply", "data/kb_supplement", "+ test_set/knowledge_gap")
d3.box("ls", 330, 700, 220, 56, "reflect_lessons.py", "propose → approve", cls="gate")
d3.box("lj", 630, 700, 230, 56, "data/lessons/lessons.json", "chỉ bài approved")
d3.edge("tr", "r", "kgc", "l", "thiếu căn cứ")
d3.edge("tl", "r", "scan", "l", "sau mỗi lượt")
d3.edge("kgc", "r", "rev", "l", "", "ew", tb=0.7)
d3.edge("scan", "r", "rev", "l", "", "ew", tb=0.3)
d3.edge("rev", "r", "sup", "l", "approved", "ew")
d3.edge("sup", "t", "kb", "b", "policy_loader nạp", "ew")
d3.edge("tr", "b", "ls", "l", "ca trượt held-out", via=[(80, 728)], ta=(80 - 20) / 220, lab_at=(205, 728))
d3.edge("ls", "r", "lj", "l", "", "ew")
d3.edge("lj", "b", "or", "l", "system prompt khi LESSONS=on", "ew", via=[(745, 780), (4, 780), (4, 286)], lab_at=(380, 780))

# ================================================================ Hình 4: cơ sở dữ liệu
d4 = D(1140, 850, "db")
d4.frame("FP", 20, 40, 1100, 560, "Portal — chỉ api/customer_store.py ghi")
A, B, C, Dx = 56, 326, 600, 880
h_cust = d4.table("cust", A, 80, 210, "customers", ["PK phone", "customer_id", "display_name · honorific", "created_at · updated_at"])
d4.table("ident", A, 230, 210, "customer_identities", ["PK kind · value", "FK phone", "kind: web/zalo/facebook", "verified · display_name"])
d4.table("sv", A, 400, 210, "schema_version", ["PK component ('portal')", "version · applied_at"])
d4.table("acc", B, 80, 214, "customer_accounts", ["PK account_id", "phone UNIQUE · customer_id", "password_hash (scrypt)", "bank_account_masked/raw"])
d4.table("asess", B, 230, 214, "auth_sessions", ["PK token", "FK account_id", "expires_at (7 ngày)"])
d4.table("staff", B, 370, 214, "staff_accounts", ["PK staff_id", "username UNIQUE", "password_hash · role_title"])
d4.table("ssess", B, 500, 214, "staff_sessions", ["PK token", "FK staff_id", "expires_at"])
h_conv = d4.table("conv", C, 80, 220, "conversations", ["PK conversation_id", "contact_id · customer_id", "channel · external_ref", "session_id · call_date", "handoff_status · ticket", "last_call_brief_json"])
d4.table("orders", C, 280, 220, "portal_orders", ["PK order_id", "contact_id · customer_id", "sku · qty · total_vnd", "payment · status"])
d4.table("msg", Dx, 80, 230, "messages", ["PK id", "FK conversation_id", "role · content · sender_name"])
d4.table("tlog", Dx, 190, 230, "conversation_tool_logs", ["PK id", "FK conversation_id", "tool_name · caller", "args/result_json · duration_ms"])
d4.table("ttr", Dx, 315, 230, "conversation_turn_traces", ["PK id", "FK conversation_id", "ttft_ms · total_ms · vnd_cost", "guardrail_approved"])
d4.table("kg", Dx, 440, 230, "conversation_knowledge_gaps", ["PK id", "FK conversation_id", "query · answer · status", "reviewed_by · applied_at"])
d4.frame("FM", 20, 620, 1100, 215, "Bộ nhớ Agent — chỉ mcp-memory ghi (src/memory/sqlite_store.py) · PRAGMA user_version = 2")
h_prof = d4.table("prof", 56, 660, 240, "customer_profiles", ["PK customer_id · key · observed_at", "value · confidence · ttl_days", "superseded · superseded_by", "source_call/turn/channel", "UNIQUE (customer_id,key) đang dùng"])
d4.table("epi", 326, 660, 240, "episodic_records", ["customer_id · session_id UNIQUE", "call_index · call_date · channel", "product_advised · price_quoted", "blocker · outcome · summary"])
d4.table("work", 596, 660, 240, "working_sessions", ["PK session_id", "state_json", "updated_at (xóa sau 30 ngày)"])
d4.table("link", 866, 660, 244, "identity_links", ["PK contact_hash (băm SĐT)", "master_customer_id", "created_at"])
fk = "FK · CASCADE"
d4.edge("ident", "t", "cust", "b", fk)
d4.edge("asess", "t", "acc", "b", fk)
d4.edge("ssess", "t", "staff", "b", fk)
d4.edge("acc", "l", "cust", "r", "phone", "ed", ta=0.3, tb=0.3)
for k, xv, tb in (("msg", None, 0.15), ("tlog", 862, 0.38), ("ttr", 850, 0.6), ("kg", 838, 0.82)):
    x, y, w, h = d4.boxes[k]
    cy = 80 + h_conv * tb
    if xv is None:
        d4.edge(k, "l", "conv", "r", ta=(cy - y) / h, tb=tb)
    else:
        d4.edge(k, "l", "conv", "r", tb=tb, via=[(xv, y + h / 2), (xv, cy)])
d4.labels.append(dict(x=995, y=60, w=len("FK conversation_id · CASCADE") * CW["s"] + 10, text="FK conversation_id · CASCADE", style="e", edge=-1))
d4.edge("cust", "l", "prof", "l", "khớp customer_id (không FK)", "ed", ta=0.3, tb=0.3,
        via=[(34, 80 + h_cust * 0.3), (34, 660 + h_prof * 0.3)], lab_at=(110, 610))

PAGE = open(os.path.join(HERE, "kien_truc_template.html"), encoding="utf-8").read()
FIGS = [(d1, "Kênh vào FastAPI tới pipeline; pipeline gọi OpenAI, ghi trace, gọi tool qua MCPToolGateway tới mcp-catalog và mcp-crm, đọc ghi bộ nhớ qua RemoteMemoryService tới mcp-memory; portal và mcp-memory cùng ghi file team4shop.db; Prometheus lấy số từ /metrics và trace_exporter."),
        (d2, "Một lượt: chuẩn hóa, định danh, call brief; trong process_turn tra sẵn, LLM chính gọi tool; order.create qua order gate, handoff.transfer qua bảng luật hành động, tool khác gọi thẳng; bộ đọc có thể chuyển lượt cho code; rồi guardrail, enforce_reply, CRITIC và PAL, reask, trace và commit."),
        (d3, "Ba caller đọc ghi qua RemoteMemoryService tới mcp-memory, nơi quản lý working, episodic, profile, identity links và semantic KB; trace và log tool đi vào knowledge gap qua nhân viên duyệt; ca trượt đi vào sổ bài học."),
        (d4, "Sơ đồ bảng của data/team4shop.db: nhóm portal với customers, tài khoản, hội thoại và các bảng con; nhóm bộ nhớ agent với customer_profiles, episodic_records, working_sessions, identity_links.")]
errs = [m for d, _ in FIGS for m in d.check()]
if errs:
    print("\n".join(errs)); sys.exit(1)
out = PAGE
for i, (d, aria) in enumerate(FIGS, 1):
    out = out.replace("{{SVG%d}}" % i, d.svg(aria))
open(os.path.join(HERE, "kien_truc_he_thong.html"), "w", encoding="utf-8").write(out)
print("ok: 4 hình, %d mũi tên, 0 lỗi hình học" % sum(len(d.edges) for d, _ in FIGS))
