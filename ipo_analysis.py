"""Small, deterministic IPO analytics for free-tier deployments."""
from math import isfinite
from typing import Literal
from pydantic import BaseModel, Field

METRICS = ("revenue", "net_income", "operating_income", "cash_flow",
           "total_assets", "total_liabilities", "total_debt", "equity", "ebitda",
           "current_assets", "current_liabilities", "cash_equivalents", "capex", "interest_expense")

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
    current_assets: float | None
    current_liabilities: float | None
    cash_equivalents: float | None
    capex: float | None
    interest_expense: float | None
    source_pages: list[int]

class Factor(BaseModel):
    category: str
    evidence: str
    implication: str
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
    growth_analysis: list[Factor]
    risk_analysis: list[Factor]
    valuation_analysis: list[Factor]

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
        for label, numerator, denominator, meaning in [
            ("Current ratio", p.current_assets, p.current_liabilities, "Current assets relative to short-term liabilities; sector and asset quality matter."),
            ("Interest coverage", p.operating_income, p.interest_expense, "Operating profit relative to reported interest expense; check debt maturities too."),
            ("Operating cash flow / profit", p.cash_flow, p.net_income, "Cash conversion relative to positive net profit; timing and working capital can affect this ratio."),
        ]:
            if finite(numerator) and finite(denominator) and denominator > 0:
                add(f"FY{p.year} {label}", f"{numerator/denominator:.2f}×", p.source_pages, meaning)
        if finite(p.cash_flow) and finite(p.capex) and p.capex >= 0:
            add(f"FY{p.year} Free cash flow", f"{p.cash_flow-p.capex:,.2f} {p.unit}", p.source_pages,
                "Operating cash flow minus reported capital expenditure; excludes financing flows.")
        if finite(p.total_debt) and finite(p.cash_equivalents):
            add(f"FY{p.year} Net debt", f"{p.total_debt-p.cash_equivalents:,.2f} {p.unit}", p.source_pages,
                "Reported debt less cash and cash equivalents; restricted cash and lease treatment may affect comparability.")
        if finite(p.net_income) and finite(p.cash_flow) and p.net_income > 0 and p.cash_flow < 0:
            add(f"FY{p.year} Cash conversion", "Negative operating cash flow", p.source_pages,
                "Positive accounting profit and negative operating cash flow warrant investigating working capital.")
    for p in full:
        older = next((q for q in full if q.year == p.year-1 and q.unit.casefold() == p.unit.casefold()
                      and q.basis == p.basis and q.source_pages), None)
        if not older or not p.source_pages:
            continue
        for label, field in [("Return on average equity", "equity"), ("Return on average assets", "total_assets")]:
            x,y = getattr(older,field),getattr(p,field)
            if finite(x) and finite(y) and x > 0 and y > 0 and finite(p.net_income):
                add(f"FY{p.year} {label}", f"{100*p.net_income/((x+y)/2):.1f}%", older.source_pages+p.source_pages,
                    "Net profit divided by average opening and closing reported balance.")
        if all(finite(v) for v in [p.revenue,older.revenue,p.net_income,older.net_income]) and p.revenue>0 and older.revenue>0:
            delta=100*(p.net_income/p.revenue-older.net_income/older.revenue)
            add(f"FY{p.year} Net margin change",f"{delta:+.1f} pp",older.source_pages+p.source_pages,
                "Margin improved versus prior year." if delta>0 else "Margin compressed versus prior year." if delta<0 else "Margin was unchanged.")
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
    for basis,unit in sorted({(p.basis,p.unit.casefold()) for p in full}):
        series = [p for p in full if p.basis==basis and p.unit.casefold()==unit and p.source_pages and finite(p.revenue) and p.revenue>0]
        if len(series)>=3 and len({p.year for p in series})==len(series):
            first,last=series[0],series[-1]
            years=last.year-first.year
            if years>=2:
                add(f"FY{first.year}–FY{last.year} Revenue CAGR",
                    f"{100*((last.revenue/first.revenue)**(1/years)-1):.1f}%",
                    first.source_pages+last.source_pages,"Annualized change between comparable reported endpoints, not a forecast.")
    return insights

def vetted_factors(factors, available_pages):
    valid=[]
    for factor in factors[:18]:
        sources=sorted(set(factor.source_pages))
        if not sources or not set(sources)<=available_pages:
            continue
        valid.append(dict(category=factor.category[:100], evidence=factor.evidence[:1200],
                          implication=factor.implication[:1200], source_pages=sources))
    return valid

def numeric_signals(periods):
    risks,growth=[],[]
    full=[p for p in periods if p.period=="full_year" and p.unit and p.basis!="unknown"]
    for p in full:
        if finite(p.cash_flow) and finite(p.net_income) and p.net_income>0 and p.cash_flow<0:
            risks.append(dict(category="Cash-flow quality", evidence=f"FY{p.year}: positive net profit, negative operating cash flow.",
                implication="Investigate working capital and non-cash earnings; one year does not establish persistent weakness.",source_pages=p.source_pages))
        prior=next((q for q in full if q.year==p.year-1 and q.basis==p.basis and q.unit.casefold()==p.unit.casefold()),None)
        if prior and finite(prior.revenue) and finite(p.revenue) and prior.revenue>0 and p.revenue>0:
            change=100*(p.revenue/prior.revenue-1)
            sources=sorted(set(prior.source_pages+p.source_pages))
            if change>0:
                growth.append(dict(category="Historical revenue growth",evidence=f"FY{p.year} revenue rose {change:.1f}% year on year.",
                    implication="Evidence of historical expansion, not proof of future demand or a specific growth driver.",source_pages=sources))
            elif change<0:
                risks.append(dict(category="Revenue contraction",evidence=f"FY{p.year} revenue fell {-change:.1f}% year on year.",
                    implication="Investigate demand, volume, pricing or disposals; cause is not established by figures alone.",source_pages=sources))
            if finite(p.net_income) and finite(prior.net_income):
                delta=100*(p.net_income/p.revenue-prior.net_income/prior.revenue)
                if delta<0:
                    risks.append(dict(category="Margin pressure",evidence=f"FY{p.year} net margin fell {-delta:.1f} percentage points.",
                        implication="Profitability weakened relative to sales; examine expenses and exceptional items.",source_pages=sources))
    return risks,growth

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
    numeric_risks,numeric_growth=numeric_signals(periods)
    data.update(growth_analysis=vetted_factors(report.growth_analysis,available_pages),
                risk_analysis=vetted_factors(report.risk_analysis,available_pages),
                valuation_analysis=vetted_factors(report.valuation_analysis,available_pages),
                numeric_risks=numeric_risks,numeric_growth=numeric_growth)
    data.update(document_type=report.document_type, summary=report.summary,
                ipo_facts=report.ipo_facts[:12], growth_drivers=report.growth_drivers[:8],
                risk_factors=report.risk_factors[:8], financials=[p.model_dump() for p in periods],
                insights=derive(periods))
    return data
