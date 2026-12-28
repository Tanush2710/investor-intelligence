"""Small, deterministic IPO analytics for free-tier deployments."""
from math import isfinite
from typing import Literal
from pydantic import BaseModel, Field

METRICS = ("revenue", "net_income", "operating_income", "cash_flow",
           "total_assets", "total_liabilities", "total_debt", "equity", "ebitda")

class Period(BaseModel):
    year: int
    period: Literal["full_year", "interim", "unknown"]
    basis: Literal["consolidated", "standalone", "unknown"]
    unit: str | None
    revenue: float | None
    net_income: float | None
    operating_income: float | None
    cash_flow: float | None
    total_assets: float | None
    total_liabilities: float | None
    total_debt: float | None
    equity: float | None
    ebitda: float | None
    source_pages: list[int]

class ReportExtraction(BaseModel):
    company: str | None
    document_year: int | None
    document_type: Literal["IPO prospectus", "Annual report", "Financial statement", "Other"]
    summary: str
    financials: list[Period]
    ipo_facts: list[str]
    growth_drivers: list[str]
    risk_factors: list[str]

def finite(value):
    return isinstance(value, (int, float)) and isfinite(value)

def derive(periods):
    """Never infer missing denominators, currency, periods or direction from unlabeled data."""
    insights = []
    def add(label, value, sources, interpretation):
        insights.append(dict(label=label, value=value, source_pages=sorted(set(sources)), interpretation=interpretation))
    full = [p for p in periods if p.period == "full_year" and p.unit and p.basis != "unknown"]
    full.sort(key=lambda p: p.year)
    for p in full:
        if not p.source_pages:
            continue
        for label, numerator, denominator in [
            ("Net profit margin", p.net_income, p.revenue),
            ("Operating margin", p.operating_income, p.revenue),
            ("EBITDA margin", p.ebitda, p.revenue),
            ("Operating cash flow / revenue", p.cash_flow, p.revenue),
        ]:
            if finite(numerator) and finite(denominator) and denominator > 0:
                add(f"FY{p.year} {label}", f"{100*numerator/denominator:.1f}%", p.source_pages,
                    "Calculated from reported figures in the same unit and period.")
        if finite(p.total_debt) and finite(p.equity) and p.equity > 0:
            add(f"FY{p.year} Debt / equity", f"{p.total_debt/p.equity:.2f}×", p.source_pages,
                "Reported interest-bearing debt relative to equity; liabilities are not substituted for debt.")
        if finite(p.net_income) and finite(p.cash_flow) and p.net_income > 0 and p.cash_flow < 0:
            add(f"FY{p.year} Cash conversion", "Negative operating cash flow", p.source_pages,
                "Positive accounting profit and negative operating cash flow warrant investigating working capital.")
    for p in full:
        older = next((q for q in full if q.year == p.year-1 and q.unit.casefold() == p.unit.casefold()
                      and q.basis == p.basis and q.source_pages), None)
        if not older or not p.source_pages:
            continue
        for label, field in [("Revenue growth", "revenue"), ("Net profit growth", "net_income"), ("Operating cash flow growth", "cash_flow")]:
            a,b = getattr(older,field), getattr(p,field)
            if finite(a) and finite(b) and a > 0:
                change = 100*(b-a)/a
                add(f"FY{p.year} {label}", f"{change:+.1f}%", older.source_pages+p.source_pages,
                    "Increased versus the preceding comparable year." if change>0 else
                    "Decreased versus the preceding comparable year." if change<0 else "Unchanged versus the preceding comparable year.")
            elif finite(a) and finite(b) and a <= 0:
                add(f"FY{p.year} {label.replace('growth', 'change')}", f"{b-a:+,.2f} {p.unit}",
                    older.source_pages+p.source_pages, "Absolute change shown because prior-year base was non-positive.")
    return insights

def as_dashboard(report, available_pages):
    periods = []
    seen = set()
    for p in report.financials[:8]:
        p.source_pages = sorted(set(p.source_pages) & available_pages)
        if not 1900 <= p.year <= 2100 or not p.source_pages:
            continue
        key = (p.year,p.period,p.basis,p.unit)
        if key in seen:
            continue
        seen.add(key)
        for name in METRICS:
            if not finite(getattr(p,name)):
                setattr(p,name,None)
        periods.append(p)
    periods.sort(key=lambda p: (p.year, p.period == "full_year",p.basis == "consolidated"))
    latest = periods[-1] if periods else None
    data = {name: (f"{getattr(latest,name):,.2f} {latest.unit or '(unit not identified)'}"
                  if latest and finite(getattr(latest,name)) else None) for name in METRICS}
    data.update(document_type=report.document_type, summary=report.summary,
                ipo_facts=report.ipo_facts[:12], growth_drivers=report.growth_drivers[:8],
                risk_factors=report.risk_factors[:8], financials=[p.model_dump() for p in periods],
                insights=derive(periods))
    return data
