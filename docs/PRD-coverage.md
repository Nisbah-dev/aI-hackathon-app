# PRD coverage

This review covers the functional requirements in PRD.docx and the prototype features in the companion product requirements document. The roadmap contains later phases.

| Requirement | Status | Implementation |
| --- | --- | --- |
| FR-01 Map visualization | Implemented | Satellite, street and seven selectable indicator layers |
| FR-02 Spatial selection | Implemented | Map selection, block selector and indicator inspector |
| FR-03 Scenario controls | Implemented for illustrative scenarios | Tree count, canopy radius, intervention area and rainfall; deterministic tree placement |
| FR-04 Environmental assessment | Implemented | Screening scores and selected-layer comparison against the area mean |
| FR-05 Water intelligence | Partial | Editable demand and source shares, indicative conservation catalogue and explicit data gaps |
| FR-06 Investment assessment | Implemented for indicative costs | Budget-constrained allocation, funded-block map and remaining budget |
| FR-07 Conversational support | Implemented with limits | Planning questions and scenario handoff to optional Gemini; offline keyword-based guidance |
| FR-08 Data transparency | Implemented for prototype | Dataset notice, field provenance, assumptions and scenario limitations |
| FR-09 Scenario comparison | Partial | Up to three in-memory comparisons and baseline indicators; no persistent project history |
| FR-10 Automated integration | Partial | CSV and GeoJSON imports, scheduled HTTPS feeds and an optional Earth Engine preparation pipeline |

## Remaining work

- Groundwater levels and quality, aquifer characteristics, recharge and surface-water availability require verified datasets and methods.
- Alternative road and development layout editing, engineering-grade impact modelling and validated feasibility remain roadmap work.
- The bundled environmental data is synthetic. Tree positions, rainfall coefficients and costs are illustrative.
- Production deployment needs identity-based access, tenant isolation, HTTPS, persistent storage, operational monitoring and independent security review. The MVP supports an optional workspace sign-in and a separate source administration token.
- Gemini generation and external feeds require the client's own credentials and endpoint verification. Live access has not been validated with a client key.

## Verification

Backend tests cover scoring, allocation, source validation and scenario calculations. Frontend lint, type checking, build and unit tests pass. Browser checks covered navigation, scenario views, copilot handoff and layouts at desktop, 768 px, 390 px and 320 px viewport widths.
