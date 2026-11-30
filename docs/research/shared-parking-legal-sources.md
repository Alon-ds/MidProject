# Authoritative Sources for a Shared-Parking Legal RAG Corpus

Retrieved: 2026-11-30

## Scope and reliability

This note identifies primary official sources for an English-language retrieval-augmented generation corpus about renting a privately owned, attached, or common-property parking space in Tel Aviv-Yafo and Israel. Most controlling materials are published only in Hebrew. Corpus ingestion should preserve the official Hebrew original and attach an English summary, source URL, retrieval date, document date or version, issuing authority, and access status. Machine-generated English text must be labeled as a translation or summary and must not be represented as an official English text.

This is source research, not legal advice. A property-specific answer normally requires the current land-register extract, the complete condominium file, and the approved permit or plan. General municipal maps and search interfaces expressly warn that displayed information may be informational rather than legally binding.

## Core legal model

The safe decision sequence is:

1. Identify the registered parcel, subparcel, owner, leases, cautions, and other registered rights in a current land-register extract.
2. Determine whether the parking space is part of a registered apartment, an attachment to a particular apartment, common property, or an unregistered allocation by reading the condominium registration order, plan, and registered bylaws.
3. Read the registered bylaws. If no special bylaws were registered, the standard bylaws in the First Schedule to the Land Law apply.
4. Compare the registered arrangement with the building permit, approved plans, and actual physical arrangement. Registration and planning legality answer different questions.
5. Check whether opening the space to customers or the general public changes the use into a parking business, requires a business licence, or requires a planning-use procedure.
6. Obtain owner, co-owner, condominium, lender, landlord, or other consent where the controlling documents and facts require it. A platform should not infer consent from possession, a key, historic use, or an address alone.

## Israeli Land Law and condominium rules

### National Legislation Database: Land Law, 5729-1969

- Issuer: Knesset, National Legislation Database.
- Direct page: https://main.knesset.gov.il/APPS/legislation/main/laws/2000416
- Original enactment PDF: https://fs.knesset.gov.il/6/law/6_lsr_208977.PDF
- Retrieved: 2026-11-30.
- Access: public and free; no account was required to view the law page or original enactment. The database page records amendments and should be preferred for currency. The original PDF is not, by itself, a consolidated current text.

High-value provisions for corpus chunking include:

- Sections 2-5 define ownership, transactions, and leases. Ownership is broad but remains subject to restrictions imposed by law or agreement.
- Section 13 generally restricts transactions in a physical part of land, subject to statutory exceptions. Do not assume that a painted parking bay can be sold or otherwise dealt with as an independent registered property unit.
- Sections 27-32 govern co-ownership, the presumption of equal shares, management and ordinary use, urgent acts, and each co-owner's right to make reasonable use that does not prevent comparable use by another co-owner. A co-owner's unilateral grant of exclusive use can therefore require fact-specific analysis.
- Sections 34 and 37-40 address disposition of a co-owner's share and dissolution of co-ownership. A share in the parcel is not automatically title to one particular parking bay.
- Sections 52, 55, and 57 define a condominium, common property, attachments, and participation shares. Under section 55, an attached part of the common property is treated, for relevant purposes, as part of the apartment to which it is attached. The registry plan and order are therefore essential.
- Sections 61-64 govern condominium bylaws and application of the standard bylaws when no special bylaws are registered. Section 62 limits changes that alter owners' rights or impose obligations without the required consent.
- Sections 69-71 concern the condominium representative body and decisions of owners. A committee member's approval should not be treated as proof that the representative body or owners validly authorized an exclusive or commercial use.
- Section 72 assigns categories of condominium disputes to the Inspector of Land Registration. It is an official dispute-resolution route, not a substitute for verifying rights before listing a space.
- Sections 77A-77F extend much of the condominium regime to buildings not registered as condominiums. Lack of condominium registration does not make shared areas ownerless or freely rentable.
- Sections 79-80 contain registration rules and exceptions for short leases. The fact that a short arrangement may not require registration does not establish that the grantor owns or is authorized to grant the parking right.
- The First Schedule contains the standard condominium bylaws. These should be ingested with the operative statute and used only when the building has no registered special bylaws.

RAG guardrail: the statute does not support a universal rule that every apartment owner may rent any parking space. The answer turns first on the registered classification and bylaws, and then on planning, contract, nuisance, access, insurance, and licensing facts. An attached parking space may be controlled with the apartment, but that does not mean it can be sold as a separate subparcel or that every public-facing rental use is permitted.

### Land Registration and Settlement Authority procedures

- Issuer: Ministry of Justice, Land Registration and Settlement of Rights Authority.
- Procedures and legal information: https://www.gov.il/he/pages/legal-info-1
- Retrieved: 2026-11-30.
- Access: public and free. The authority states that the condominium order, bylaws, and plan are foundation documents open to public inspection, subject to the applicable procedure and restrictions for other material in a file.

This source is useful for interpreting what the registry will supply and how the authority treats condominium files. It should not displace the statute, registered instruments, or official gazette text.

## Building-specific land-registration documents

### Current land-register extract

- Issuer: Ministry of Justice, Land Registration and Settlement of Rights Authority.
- Service page: https://www.gov.il/he/service/land_registration_extract
- Official English service page: https://www.gov.il/en/service/land_registration_extract
- Official user guide: https://www.gov.il/BlobFolder/generalpage/guide-new-registration-extract/ar/new_registration_extract_public.pdf
- Retrieved: 2026-11-30.
- Access: online payment is required. The user must know the block and parcel and, for an apartment in a registered condominium, generally the subparcel. An email address and payment details are required. The electronically signed extract is the official output; a saved printout may not preserve the electronic signature's evidentiary properties.

The extract can identify registered owners or lessees, subparcel, mortgages, cautions, easements, and references to creating instruments. A concentrated condominium extract is useful for orientation but provides less detail than a full extract for the relevant subparcel. The extract usually does not, by itself, show the geometry or bay number of an attached parking space; use it to locate and order the condominium file.

### Condominium registration order, plan, and bylaws

- Issuer: Ministry of Justice, Land Registration and Settlement of Rights Authority.
- Service page: https://www.gov.il/he/service/common_house_files
- Ordering system: https://fileextractor.justice.gov.il/tabu
- Retrieved: 2026-11-30.
- Access: public inspection is available, but online document production requires identifying the file, payment, an email address, and payment-card details. The service says electronically signed scanned files are normally made available by email within 24 hours. No proof of ownership is stated as a condition for ordering public foundation documents.

The registration file may include:

- the condominium registration order, which establishes the registered units and attachments;
- the condominium plan, which locates and numbers units, parking attachments, and common areas; and
- special registered bylaws, if any. If no special bylaws are registered, the standard bylaws in the First Schedule to the Land Law apply.

The ordering service warns that not every file contains special bylaws and not every amendment file contains a plan. Older files may contain an agreement instead of bylaws. A reliable workflow may therefore require the original registration file plus every amendment file referenced by the extract.

### Documents that the user must supply

The public registry services do not normally provide private contracts or unregistered arrangements. Request relevant user-held documents where applicable:

- sale agreement and its parking schedule;
- apartment lease and landlord consent;
- sharing or allocation agreement among co-owners;
- condominium meeting resolutions or representative-body records;
- lender, housing-company, or Israel Land Authority approvals;
- correspondence showing a revocable permission or historic allocation; and
- insurance terms and access-device rules.

These documents can be decisive between the parties but must not be described as registered title unless verified against the register. Personal documents require the user's authorization and should not be fetched or exposed as public corpus material.

## Planning, building, and parking controls

### Planning and Building (Installation of Parking Places) Regulations, 5743-1983

- Issuer: Planning Administration, Government of Israel.
- Official 2016 regulations and professional guidance: https://www.gov.il/BlobFolder/policy/guidelines_for_new_parking_regulations_2016/he/guidelines_for_new_parking_regulations_2016.pdf
- Additional official professional guidance: https://www.gov.il/BlobFolder/policy/guidelines_parking_regulations/he/binder_instructions_parking.pdf
- Planning and building legislation index: https://www.gov.il/he/pages/planning_building_laws?chapterindex=0
- Retrieved: 2026-11-30.
- Access: public and free.

These regulations set parking requirements for planning and permitting, including proximity-based rules for mass-transit systems and powers to set different standards through plans. They do not determine private ownership of a bay. Corpus answers should keep the title question separate from whether the permit, plan, accessibility designation, or required-parking function allows the proposed use.

### Tel Aviv-Yafo planning policies and spatial guidance

- Issuer: Tel Aviv-Yafo Municipality and Local Planning and Building Committee.
- Policy documents: https://www.tel-aviv.gov.il/Residents/Construction/Pages/PolicyDocuments.aspx
- Building-licensing and permit search: https://www.tel-aviv.gov.il/Residents/Construction/Pages/LocatingRequest.aspx
- Municipal GIS: https://gisn.tel-aviv.gov.il/
- Retrieved: 2026-11-30.
- Access: the public search, linked scanned application documents, policy page, and GIS are generally public and free. The municipality also offers additional property-specific material through its resident portal; documents shown there can depend on authentication and the user's authorization.

The policy page includes parking-specific committee policies, including parking-standard calculation, parking facilities, attachment limits, and treatment of accessible parking. Of particular importance, the municipality states that an accessible parking place is for holders of an official disabled parking permit and may not be attached to an apartment; it is to be marked as common property during condominium registration or amendment. Do not offer an accessible bay as an ordinary rentable space.

The permit search allows searching by address, application number, or block and parcel and may expose applications, statuses, professional opinions, committee decisions, permits, and linked scans. The GIS exposes layers for plans, applications, permits, and easements. The GIS itself warns that it is informational, measurements from scanned maps must not be relied on, and the display is not valid evidence for a legal proceeding. Use GIS to discover records, not as conclusive proof.

### National planning-information system

- Issuer: Planning Administration, Government of Israel.
- Direct site: https://www.mavat.iplan.gov.il/
- Retrieved: 2026-11-30.
- Access: public and free, without an account for ordinary search and document viewing.

The system provides plans, plan provisions, drawings, applications, appeals, agendas, minutes, and decisions. It states that local-committee information is supplied by those committees, may be incomplete, is not an official legally binding publication, and yields to official state publications in a conflict. Use it to identify the applicable plan and retrieve official attachments, then preserve the status and publication metadata.

### Formal planning information and permit files

For a property-specific conclusion, the user may need an official information file, certified copy, or complete municipal building file rather than only public search results. Such requests may require municipal authentication, proof of connection to the property or authorization, a professional applicant, and/or a fee, depending on the service and document. The open permit-search interface does not guarantee that every historic or restricted document is publicly downloadable. The corpus should say "request from the municipality or obtain from the owner/professional" when the open interface does not expose the required permit and approved plan.

## Tel Aviv municipal bylaws and business licensing

### Municipal bylaw collection and parking bylaw

- Issuer: Tel Aviv-Yafo Municipality.
- Official bylaw collection: https://www.tel-aviv.gov.il/About/Pages/Bylaws.aspx
- Parking bylaw PDF: https://www.tel-aviv.gov.il/Bylaws/%D7%97%D7%95%D7%A7%20%D7%A2%D7%96%D7%A8%20%D7%9C%D7%AA%D7%9C-%D7%90%D7%91%D7%99%D7%91-%D7%99%D7%A4%D7%95%20%28%D7%94%D7%A2%D7%9E%D7%93%D7%AA%20%D7%A8%D7%9B%D7%91%20%D7%95%D7%97%D7%A0%D7%99%D7%99%D7%AA%D7%95%29.pdf
- Retrieved: 2026-11-30.
- Access: public and free.

The Tel Aviv-Yafo Parking and Standing Bylaw, 5744-1983 primarily regulates street parking, signed parking arrangements, permits, enforcement, towing, and obstruction. It is relevant to vehicle access and curb conduct, but it does not establish title to a private building space or authorize its rental. The municipal collection warns that official gazette text controls if its copy conflicts with an official publication.

### When operation may become a licensable parking business

- Issuer: Tel Aviv-Yafo Municipality, Business Licensing Department.
- Official licence-requirement table: https://www.tel-aviv.gov.il/Business/BusinessLicense/Pages/Requirements.aspx
- Application process: https://www.tel-aviv.gov.il/Business/BusinessLicense/Pages/RequestApplication.aspx
- Change of use or business-use procedure: https://www.tel-aviv.gov.il/Business/BusinessLicense/Pages/Exceptions.aspx
- Retrieved: 2026-11-30.
- Access: guidance is public and free. Filing and case-status services can require identification, applicant documents, professional submissions, fees, and authentication.

The municipality identifies a covered or underground car park larger than 500 square metres that is paid or open to the general public as a business-licensing item, while excluding a car park used only by a building's employees or residents. This threshold does not imply that every smaller or individual shared-space arrangement is automatically lawful or exempt from all other controls. Scale, public access, approved use, fire safety, accessibility, nuisance, tax, insurance, and the specific licence order may matter. Where classification is uncertain, the municipality provides a process to request an official determination of whether a business requires a licence.

The municipality also explains that a business use consistent with the applicable plan but inconsistent with the building permit may require a change-of-use process, and a use inconsistent with the plan may require a different planning procedure. A platform should flag repeated public or commercial operation for municipal review rather than treating a private ownership document as sufficient.

## Public, paid, authenticated, and user-supplied matrix

| Material | Publicly discoverable | Payment | Authentication or authorization | Best use |
| --- | --- | --- | --- | --- |
| Land Law and legislative history | Yes | No | No | General legal rules and amendment tracking |
| Tel Aviv bylaws and policy pages | Yes | No | No | Municipal rules, policy, and discovery |
| National planning plans and attachments | Yes | No | No for ordinary viewing | Identify applicable plans and official attachments |
| Tel Aviv permit/application search and many scans | Usually | No | No for public results; resident-only records may require login | Discover permits, decisions, and linked scans |
| Municipal GIS | Yes | No | No | Discovery only; not conclusive legal evidence |
| Current land-register extract | Public service | Yes | Payment details and record identifiers; no ownership proof stated | Current registered rights and encumbrances |
| Condominium order, plan, and bylaws | Public-inspection documents | Yes for online production | File identifiers, email, and payment details; no ownership proof stated | Determine attachment and common-property status |
| Complete or certified municipal building file, formal information response | Varies | May apply | May require login, authorization, or professional applicant | Property-specific approved use and permit evidence |
| Sale contract, private lease, sharing agreement, consents, insurance | No | Not a public-service question | User or authorized party must provide | Contractual authority and restrictions |
| Unregistered housing-company or authority records | Limited | May apply | Right-holder authentication or authorization often required | Rights where the land register is incomplete |

## Recommended corpus fields and answer guardrails

For every chunk, store: issuing authority, official title, normalized English title, original language, source URL, retrieval date, publication or last-update date, legal status, geographic scope, document type, access class, fee/authentication requirement, and whether the text is official, translated, summarized, or merely informational.

Answers should:

- ask for block, parcel, and subparcel or enough information to obtain them;
- distinguish ownership, exclusive-use allocation, attachment, and common property;
- never infer a parking attachment from an apartment advertisement, painted number, gate remote, tax bill, GIS geometry, or longstanding practice alone;
- distinguish a short contractual permission from transfer of a registered property right;
- check registered special bylaws before applying the standard bylaws;
- check original and amendment condominium files;
- verify the permit and approved plan separately from title;
- reject ordinary listing of an accessible bay or any space whose lawful access would block common property, emergency access, or another owner's use;
- avoid asserting that a business licence is unnecessary solely because only one bay is offered; and
- refer ambiguous co-ownership, common-property, planning-use, or consent questions to an Israeli property lawyer or the competent official authority.

## Key conclusions

1. There is no reliable address-only answer. The current extract plus the condominium order, plan, and bylaws are the minimum authoritative title package for a registered condominium.
2. A parking bay may be an apartment attachment, common property, part of a separately registered unit, or only an unregistered contractual allocation. Those categories have materially different consequences.
3. Possession or historic exclusive use is not enough to prove authority to rent. Common-property or co-owned spaces can require consent under the statute and registered bylaws.
4. Title and planning legality are separate. The building permit and applicable plans must support the physical bay, access, and proposed use.
5. Public official sources cover statutes, bylaws, planning records, and record-discovery interfaces. The decisive registry products are public-inspection records but are normally paid online outputs. Private contracts, consents, and some authenticated municipal or housing records must come from the user or an authorized professional.
6. Tel Aviv's street-parking bylaw does not authorize private-space rental. A larger, covered, paid, or public-facing operation can trigger business-licensing and planning-use review.
