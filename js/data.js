/**
 * Meridiens - AI & Trade Innovation Lab / Applied Intelligence Studio
 * Central Data Configuration for Open Standards, Trade & Compliance Engines,
 * Deterministic Protocols, Civil & BIM Systems, and Advisory Services.
 */

const ECOSYSTEM_CATEGORIES = [
    { id: "all", label: "All" },
    { id: "standards", label: "Standards & Open Source" },
    { id: "trade", label: "Trade & Compliance" },
    { id: "protocols", label: "Deterministic Protocols" },
    { id: "civil-bim", label: "Civil & BIM Engineering" }
];

const PRODUCTS_DATA = [
    {
        id: "open-trade-commons",
        title: "Open Trade Commons",
        category: "standards",
        badge: "Open Standard · v1.1.1",
        summary: "Open, evidence-based regulatory trade compliance infrastructure.",
        description: "Apache-2.0 and CC BY 4.0 public infrastructure providing JSON Schema 2020-12 and OpenAPI 3.1 specifications so exporters, customs authorities, and independent auditors can inspect, reproduce, and contest regulatory trade decisions.",
        techStack: ["JSON Schema 2020-12", "OpenAPI 3.1", "Apache-2.0", "CC BY 4.0"],
        status: "Release v1.1.1",
        linkText: "View Repository",
        url: "https://github.com/kadsam123/open-trade-commons"
    },
    {
        id: "meridian-flow",
        title: "Meridian Flow",
        category: "trade",
        badge: "Commercial Engine",
        summary: "Deterministic cross-border tariff, HS classification, and Trade Decision Passport engine.",
        description: "Auditable trade compliance engine built for cross-border tariff screening, HS classification, and structured Trade Decision Passports, with native support for x402 machine-to-machine settlement and BYOK deployment.",
        techStack: ["Trade Decision Passport", "HS & Tariff Engine", "x402 Settlement", "BYOK"],
        status: "Active Deployment",
        linkText: "Explore Engine",
        url: "https://meridian-tariff-shield.streamlit.app/"
    },
    {
        id: "atlas-corr",
        title: "AtlasCorr AI",
        category: "trade",
        badge: "Developer Connector",
        summary: "Universal MCP & SKILL.md developer connector for deterministic compliance checks.",
        description: "Enables AI coding agents (Claude Code, Cursor, VS Code) and enterprise portals to execute deterministic cross-border compliance checks and dynamic trade corridor orchestration through standardized tool interfaces.",
        techStack: ["MCP", "SKILL.md", "FastAPI", "Corridor Modeling"],
        status: "Production Ready",
        linkText: "Launch Portal",
        url: "https://atlas-corr.meridiens.co/sme.html"
    },
    {
        id: "mbp-studio",
        title: "Mastery Brick Protocol (MBP)",
        category: "protocols",
        badge: "Deterministic Protocol",
        summary: "100% deterministic (zero-AI) operational expertise graph.",
        description: "Knowledge governance protocol featuring immutable append-only BrickVersion snapshots and weighted, cycle-protected BrickRelation graphs for auditable institutional expertise and engineering traceability.",
        techStack: ["Zero-AI Core", "BrickVersion", "BrickRelation DAG", "PostgreSQL / TS"],
        status: "Brick Core v1",
        linkText: "Request Protocol Spec",
        url: "contact.html?subject=Mastery%20Brick%20Protocol%20(MBP)%20Inquiry"
    },
    {
        id: "pica-ifc",
        title: "PICA & IFC Compliance",
        category: "civil-bim",
        badge: "Civil & BIM",
        summary: "Deterministic BIM/IFC building code auditing and civil engineering technical memory.",
        description: "Combines deterministic IFC geometric compliance verification with a structured technical memory repository for civil works standards, regulatory dossiers, and high-precision engineering documentation.",
        techStack: ["IfcOpenShell", "BIM / IFC", "Deterministic Auditing", "Python"],
        status: "Active Prototype",
        linkText: "View IFC Repository",
        url: "https://github.com/kadsam123/ifc-compliance-swarm"
    },
    {
        id: "connect-expert",
        title: "Connect to the Expert",
        category: "protocols",
        badge: "HITL Escalation",
        summary: "Human-in-the-loop (HITL) escalation and verified specialist routing layer.",
        description: "Operationalizes AEI's EPISTEMIC_SILENCE boundary by converting high-uncertainty regulatory and technical edge cases into structured escalation briefs routed instantly to verified domain specialists.",
        techStack: ["HITL Routing", "Epistemic Silence", "FastAPI", "Structured Triage"],
        status: "Live Prototype",
        linkText: "Inquire About HITL",
        url: "contact.html?subject=Connect%20to%20the%20Expert%20HITL%20Inquiry"
    },
    {
        id: "byok-connector",
        title: "OpenBYOK Trade Connector",
        category: "standards",
        badge: "Open Source",
        summary: "Zero-retention client connector for private cloud execution.",
        description: "Auditable, lightweight Python and TypeScript middleware ensuring enterprise manifests, keys, and compliance traces remain isolated within client-controlled cloud environments.",
        techStack: ["Python", "TypeScript", "MIT License", "Zero Retention"],
        status: "Public Organization",
        linkText: "View on GitHub",
        url: "https://github.com/18138711-canada"
    }
];

const SERVICES_DATA = [
    {
        id: "rapid-compliance-deploy",
        title: "72-Hour Rapid Compliance Deployment",
        category: "consulting",
        badge: "Enterprise Turnkey",
        deliverable: "Private BYOK Instance Setup",
        description: "Turnkey installation of internal compliance and manifest-auditing agents directly within your enterprise cloud infrastructure.",
        timeline: "3 Business Days"
    },
    {
        id: "supply-chain-audit",
        title: "Trade Corridor & Tariff Vulnerability Audit",
        category: "consulting",
        badge: "Advisory",
        deliverable: "Comprehensive Risk & Entitlement Matrix",
        description: "Full diagnostic of cross-border inventory and commercial manifests to quantify tariff exposure and unlock non-repayable government funding.",
        timeline: "1 - 2 Weeks"
    }
];
