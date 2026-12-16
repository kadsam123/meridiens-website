/**
 * Meridiens - Applied Intelligence Studio & Research Lab
 * Central Data Configuration:
 *   - Open-Source Standards & Tooling (detailed publicly with repositories)
 *   - Commercial & New Lab Initiatives (high-level capability framing only)
 *   - Custom Deployments & Enterprise Collaboration (merged into Solutions)
 */

const ECOSYSTEM_CATEGORIES = [
    { id: "all", label: "All" },
    { id: "standards", label: "Open Specs & Source" },
    { id: "trade", label: "Trade & Compliance" },
    { id: "protocols", label: "Deterministic Protocols" },
    { id: "civil-bim", label: "Civil & BIM Engineering" }
];

const PRODUCTS_DATA = [
    {
        id: "open-trade-commons",
        title: "Open Trade Commons (OTC)",
        category: "standards",
        badge: "Open Specification · v1.1.1",
        summary: "Open, evidence-based regulatory trade compliance infrastructure.",
        description: "Apache-2.0 and CC BY 4.0 public infrastructure providing JSON Schema 2020-12 and OpenAPI 3.1 specifications so exporters, customs authorities, and independent auditors can inspect, reproduce, and contest regulatory trade decisions.",
        techStack: ["JSON Schema 2020-12", "OpenAPI 3.1", "Apache-2.0", "CC BY 4.0"],
        status: "Open Source · v1.1.1",
        linkText: "View Repository",
        url: "https://github.com/kadsam123/open-trade-commons"
    },
    {
        id: "byok-connector",
        title: "OpenBYOK Trade Connector",
        category: "standards",
        badge: "Open Source",
        summary: "Zero-retention client connector for private cloud execution.",
        description: "Auditable, lightweight Python and TypeScript middleware ensuring enterprise manifests, API keys, and compliance traces remain strictly isolated within client-controlled cloud environments.",
        techStack: ["Python", "TypeScript", "MIT License", "Zero Retention"],
        status: "Open Source",
        linkText: "View on GitHub",
        url: "https://github.com/kadsam123"
    },
    {
        id: "meridian-flow",
        title: "Meridian Flow",
        category: "trade",
        badge: "Commercial Engine",
        summary: "Deterministic cross-border tariff screening and Trade Decision Passports.",
        description: "Verifiable compliance engine built for cross-border tariff engineering, HS classification, and structured Trade Decision Passports with machine-to-machine settlement readiness and private BYOK deployment.",
        techStack: ["Trade Decision Passports", "Tariff Screening", "M2M Settlement", "BYOK"],
        status: "Active Deployment",
        linkText: "Request Access",
        url: "contact.html?subject=Meridian%20Flow%20Evaluation%20Access"
    },
    {
        id: "atlas-corr",
        title: "AtlasCorr AI",
        category: "trade",
        badge: "Developer Connector",
        summary: "Universal agent connector and corridor orchestration portal.",
        description: "Connects AI coding agents (Claude Code, Cursor, VS Code) and trade portals to deterministic compliance verification and cross-border corridor modeling through standardized MCP and SKILL interfaces.",
        techStack: ["MCP", "SKILL.md", "Corridor Modeling", "API Gateway"],
        status: "Production Ready",
        linkText: "Request Access",
        url: "contact.html?subject=AtlasCorr%20AI%20Evaluation%20Access"
    },
    {
        id: "dzair-teranga",
        title: "Dzair Teranga",
        category: "trade",
        badge: "Corridor Prototype",
        summary: "Bilateral trade document clearance and shipment traceability workspace.",
        description: "High-level corridor operations prototype exploring structured regulatory document control, pre-departure clearance tracking, and goods inflow traceability across emerging North–West Africa trade lanes.",
        techStack: ["Document Control", "Corridor Traceability", "Clearance Gates"],
        status: "Lab Prototype",
        linkText: "Request Corridor Brief",
        url: "contact.html?subject=Dzair%20Teranga%20Corridor%20Inquiry"
    },
    {
        id: "mbp-studio",
        title: "Mastery Brick Protocol (MBP)",
        category: "protocols",
        badge: "Deterministic Protocol",
        summary: "Deterministic, zero-AI protocol for versioned operational expertise.",
        description: "Structured knowledge governance initiative designed to capture, version, and relate institutional engineering expertise deterministically—ensuring auditable traceability without probabilistic black-box drift.",
        techStack: ["Zero-AI Core", "Versioned Expertise", "Audit Traceability"],
        status: "Lab Initiative",
        linkText: "Request Overview",
        url: "contact.html?subject=Mastery%20Brick%20Protocol%20(MBP)%20Inquiry"
    },
    {
        id: "connect-expert",
        title: "Connect to the Expert",
        category: "protocols",
        badge: "HITL Escalation",
        summary: "Human-in-the-loop escalation and verified specialist routing layer.",
        description: "Operationalizes AEI's EPISTEMIC_SILENCE boundary by converting high-uncertainty regulatory and technical edge cases into structured escalation briefs routed to verified domain specialists.",
        techStack: ["HITL Escalation", "Epistemic Silence", "Specialist Routing"],
        status: "Lab Prototype",
        linkText: "Inquire About HITL",
        url: "contact.html?subject=Connect%20to%20the%20Expert%20Inquiry"
    },
    {
        id: "pica-ifc",
        title: "IFC Compliance & PICA",
        category: "civil-bim",
        badge: "Open Source + Lab",
        summary: "Deterministic BIM/IFC code auditing paired with civil engineering memory.",
        description: "Open-source deterministic IFC building-code verification engine paired with our internal PICA engineering documentation memory initiative for civil works standards and regulatory dossier assurance.",
        techStack: ["IfcOpenShell", "BIM / IFC", "Open-Source Auditing", "Civil Docs"],
        status: "Open Source + Prototype",
        linkText: "View IFC Repository",
        url: "https://github.com/kadsam123/ifc-compliance-swarm"
    }
];

const SERVICES_DATA = [
    {
        id: "rapid-compliance-deploy",
        title: "Private BYOK Compliance Deployment",
        category: "consulting",
        badge: "Turnkey Integration",
        deliverable: "Isolated Cloud Instance & Verification Stack",
        description: "Deploy deterministic compliance verification and manifest-auditing pipelines directly inside your own cloud perimeter—zero external data retention and full institutional control.",
        timeline: "3 Business Days"
    },
    {
        id: "supply-chain-audit",
        title: "Corridor & Regulatory Architecture Review",
        category: "consulting",
        badge: "Systems Collaboration",
        deliverable: "Verifiable Risk & Dossier Architecture Brief",
        description: "Focused technical engagement diagnosing cross-border tariff exposure, document hold-points, and deterministic verification paths for trade or engineering teams.",
        timeline: "1 - 2 Weeks"
    }
];
