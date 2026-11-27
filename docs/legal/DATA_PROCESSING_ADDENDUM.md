# Data Processing Addendum (DPA)

**Version:** 1.0
**Effective Date:** Upon acceptance of Terms of Service

---

## 1. Parties and Scope

This Data Processing Addendum ("DPA") forms part of the Terms of Service between **KriyoTech Labs Private Limited** ("Processor") and the Customer ("Controller").

This DPA applies to all Personal Data processed by Processor on behalf of Controller in connection with the KriyoPay Platform.

---

## 2. Definitions

| Term | Definition |
|------|------------|
| **Personal Data** | Any information relating to an identified/identifiable natural person |
| **Processing** | Any operation on Personal Data (collection, storage, use, disclosure, etc.) |
| **Data Subject** | The individual to whom Personal Data relates |
| **Subprocessor** | Third party engaged by Processor to process Personal Data |
| **Supervisory Authority** | Data Protection Board of India (or EU equivalent) |

---

## 3. Processing Details

| Aspect | Details |
|--------|---------|
| **Subject Matter** | Business operations management (invoices, payments, fleet, procurement) |
| **Duration** | Term of Terms of Service + 90 days post-termination |
| **Nature** | Cloud-based SaaS delivery, analytics, support |
| **Purpose** | Service delivery, billing, compliance, security, improvement |

### Categories of Personal Data
- Contact: Name, email, phone, address
- Identity: Government IDs (PAN, Aadhaar - hashed), photos
- Financial: Bank accounts, payment details, tax IDs (GSTIN, PAN)
- Professional: Role, department, employment info
- Location: GPS coordinates (drivers, with consent)
- Technical: IP, device ID, logs, cookies

### Categories of Data Subjects
- Customer employees (admins, finance, purchase, drivers)
- Vendors/suppliers
- Customer's customers (fleet tracking)
- Website visitors

---

## 4. Processor Obligations

### 4.1 Processing Only on Instructions
- Process only per documented Controller instructions
- No incompatible further processing
- Inform Controller if instruction violates law

### 4.2 Confidentiality
- Ensure personnel bound by confidentiality
- Need-to-know access principle
- Regular security training

### 4.3 Security Measures
Per Security Appendix:
- Encryption (TLS 1.2+, AES-256)
- Field-level PII encryption
- RBAC, MFA, session management
- VPC, WAF, DDoS protection
- Annual penetration testing
- Vulnerability management (SLAs)

### 4.4 Subprocessors
- Written agreement with equivalent protections
- Current Subprocessors listed in Appendix A
- **Prior written notice** for new Subprocessors (30 days)
- Controller may object within 15 days
- Processor liable for Subprocessor acts

### 4.5 Data Subject Rights Assistance
- Respond to DSAR within 15 days
- Provide tools for rectification, erasure, portability
- Notify Controller of direct Data Subject requests

### 4.6 Breach Notification
- Notify Controller within **24 hours** of awareness
- Include: nature, categories, affected count, consequences, measures taken
- Cooperate with regulatory notifications

### 4.7 Data Protection Impact Assessment (DPIA)
- Assist Controller with DPIAs when required
- Provide necessary information

### 4.8 Records of Processing
- Maintain records per Article 30 GDPR / Section 10 DPDP
- Available to Controller on request

---

## 5. Controller Obligations

### 5.1 Lawful Basis
Controller ensures lawful basis for all processing (consent, contract, legal obligation, legitimate interest).

### 5.2 Data Subject Notices
Controller provides privacy notices to Data Subjects.

### 5.3 Data Accuracy
Controller ensures data accuracy, completeness.

### 5.4 Data Subject Rights
Controller handles DSARs, forwards to Processor when needed.

---

## 6. International Transfers

- **No transfers outside India** for core processing
- All Subprocessors located in India
- Adequacy decisions not applicable (India)

---

## 7. Data Retention and Deletion

| Event | Action |
|-------|--------|
| **Active Subscription** | Retain per Retention Schedule |
| **Termination** | Delete/anonymize within 90 days |
| **Data Subject Request** | Erase within 30 days (subject to exceptions) |
| **Legal Hold** | Suspend deletion until released |

**Deletion Method**: Cryptographic erasure (key destruction) + physical deletion.

---

## 8. Audit Rights

### 8.1 Controller Audit
- Annual audit right (or after security incident)
- 30 days written notice
- Scope: Security, subprocessors, records, compliance
- During business hours, minimal disruption
- Processor provides: certifications, test results, policies

### 8.2 Certifications
- SOC 2 Type II (in progress)
- ISO 27001 (planned 2025)
- Reports shared under NDA

---

## 9. Liability and Indemnification

### 8.1 Processor Liability
- Liable for DPA breaches
- Cap: 12 months fees (per Terms)
- Not liable for Controller instruction violations

### 8.2 Indemnification
- Processor indemnifies: Subprocessor breaches, security failures
- Controller indemnifies: Instruction violations, data legality

---

## 9. Term and Termination

### 9.1 Term
Aligns with Terms of Service.

### 8.2 Termination Effects
- Processor deletes/returns all Personal Data within 90 days
- Certification of destruction provided
- Retain only for legal obligations

---

## 10. General

- **Governing Law**: Laws of India
- **Jurisdiction**: Courts of Mumbai
- **Amendments**: Written agreement
- **Severability**: Standard
- **Entire Agreement**: With Terms, SLA, Privacy Policy

---

## Appendix A: Current Subprocessors

| Subprocessor | Purpose | Location | Safeguards |
|--------------|---------|----------|------------|
| AWS (Amazon Web Services) | Cloud hosting | Mumbai, Hyderabad | DPA, SCCs, ISO 27001 |
| Razorpay | Payment processing | India | PCI DSS, RBI compliance |
| Zoho / SendGrid | Transactional email | India / US | DPA, EU SCCs (if applicable) |
| Google Maps | Geolocation | India / US | DPA, API terms |
| Sentry | Error tracking | US / EU | DPA, EU SCCs |
| PostHog / Mixpanel | Analytics | EU / US | DPA, EU SCCs |

---

## Appendix B: Security Measures Summary

| Control | Implementation |
|---------|----------------|
| Encryption in Transit | TLS 1.2+ everywhere |
| Encryption at Rest | AES-256 (AWS KMS) |
| Field-Level Encryption | Fernet (AES-256) with key rotation |
| Access Control | RBAC, MFA, JWT, session mgmt |
| Network Security | VPC, Security Groups, WAF, DDoS |
| Vulnerability Management | Automated scans, 30-day SLA for critical |
| Penetration Testing | Annual (external), quarterly (internal) |
| Incident Response | 24/7 on-call, 1hr SEV-1 response |
| Logging & Monitoring | Centralized (Sentry, Grafana), 90-day retention |
| Backup & Recovery | Daily automated, PITR, 90-day retention |
| Personnel Security | Background checks, annual training, NDAs |

---

## Appendix C: Data Subject Rights Workflow

| Right | Controller Action | Processor Support |
|-------|-------------------|-------------------|
| Access | Receive request → forward to Processor | Provide data export within 10 days |
| Rectification | Update in Platform | Confirm update within 5 days |
| Erasure | Initiate deletion | Cryptographic erasure + DB deletion |
| Portability | Request export | Provide JSON/CSV within 10 days |
| Restriction | Flag in Platform | Suppress processing |
| Objection | Assess legitimacy | Cease processing if upheld |

---

**Signed by Processor:**

**KriyoTech Labs Private Limited**

Authorized Signatory: _________________________
Date: _________________________

**Signed by Controller:**

**Customer Name:** _________________________
Authorized Signatory: _________________________
Date: _________________________