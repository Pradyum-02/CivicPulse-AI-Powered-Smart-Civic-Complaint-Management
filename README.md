
<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&amp;color=0:064E3B,50:059669,100:34D399&amp;height=230&amp;section=header&amp;text=CivicPulse&amp;fontSize=80&amp;fontColor=FFFFFF&amp;animation=fadeIn&amp;fontAlignY=38&amp;desc=AI-Powered%20Smart%20Civic%20Complaint%20Management&amp;descAlignY=60&amp;descSize=17" width="100%" alt="CivicPulse Banner"/>

<a href="#-getting-started">
  <img src="https://img.shields.io/badge/GET_STARTED-059669?style=for-the-badge&logo=rocket&logoColor=white"/>
</a>
<a href="#%EF%B8%8F-system-architecture">
  <img src="https://img.shields.io/badge/ARCHITECTURE-064E3B?style=for-the-badge&logo=diagramsdotnet&logoColor=white"/>
</a>
<a href="#-testing--quality-assurance">
  <img src="https://img.shields.io/badge/TESTING-047857?style=for-the-badge&logo=checkmarx&logoColor=white"/>
</a>

<br/><br/>

<img src="https://readme-typing-svg.demolab.com?font=Inter&weight=600&size=19&pause=1500&color=10B981&center=true&vCenter=true&width=650&lines=Report.+Resolve.+Transform.;Smarter+Communities.+Better+Governance.;AI-Powered+Civic+Issue+Management.;Technology+for+a+Better+Tomorrow." alt="CivicPulse Tagline"/>

<br/>

![React](https://img.shields.io/badge/React-20232A?style=flat-square&logo=react&logoColor=61DAFB)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Supabase](https://img.shields.io/badge/Supabase-181818?style=flat-square&logo=supabase&logoColor=3FCF8E)
![ONNX](https://img.shields.io/badge/ONNX-005CED?style=flat-square&logo=onnx&logoColor=white)
![PostGIS](https://img.shields.io/badge/PostGIS-336791?style=flat-square&logo=postgresql&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-Supported-0078D4?style=flat-square&logo=windows&logoColor=white)

<br/>

**Bridging the gap between citizens and civic authorities through intelligent technology.**

A mobile-first civic issue management platform designed to simplify public complaint reporting, automate departmental routing, and provide transparent, evidence-driven resolution.

</div>

---

## 📑 Table of Contents

- [Overview](#-overview)
- [Live Screenshots](#live-screenshots)
- [The Problem](#-the-problem)
- [Our Solution](#-our-solution)
- [Key Features](#-key-features)
- [User Workspaces](#-user-workspaces)
- [Complaint Lifecycle](#-complaint-lifecycle)
- [System Architecture](#%EF%B8%8F-system-architecture)
- [Technology Stack](#%EF%B8%8F-technology-stack)
- [Artificial Intelligence](#-artificial-intelligence)
- [Database & Security](#%EF%B8%8F-database--security)
- [Getting Started](#-getting-started)
- [Demonstration Accounts](#-demonstration-accounts)
- [Application Routes](#-application-routes)
- [Project Structure](#-project-structure)
- [Testing & Quality Assurance](#-testing--quality-assurance)
- [Documentation](#-documentation)
- [Acknowledgements & Attribution](#-acknowledgements--attribution)

---

## 🌍 Overview

**CivicPulse** is an intelligent civic issue reporting and resolution platform that connects citizens, municipal workers, and administrators through a centralized digital ecosystem.

Citizens can report civic issues directly from their phones using photographic evidence and geographical coordinates. Complaints are routed to eligible workers, repairs are reviewed by administrators, and the original complainant can confirm or reopen the resolution.

The platform combines modern web technologies, geospatial intelligence, private evidence storage, and local AI inference to create a transparent and accountable civic management experience.

> **Our vision:** Make civic issue reporting as simple as taking a photograph, while making resolution transparent, accountable, and accessible.

---

## Live Screenshots

Captured in Google Chrome on the production site. Personal details, tracking numbers, complaint locations, and private evidence are masked.

**Hosting status, 15 December 2026 (IST).** The [portal](https://civicpulse-smart-civic.vercel.app/), [backend health check](https://civicpulse-smart-api.vercel.app/api/health) and [API documentation](https://civicpulse-smart-api.vercel.app/docs) returned HTTP 402 during a Vercel usage pause. Both aliases remain assigned. See [production recovery](OPERATIONS.md#production-recovery).

### Public Website

<table>
<tr><th>Homepage (desktop)</th><th>Homepage (mobile)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img1.png"><img src="docs/screenshots/img1.png" width="600" alt="Homepage (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img2.png"><img src="docs/screenshots/img2.png" width="310" alt="Homepage (mobile)"/></a></td>
</tr>
</table>

<details>
<summary>More public website screens</summary>

<table>
<tr><th>Guest reporting form (mobile)</th><th>Complaint tracking (mobile)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img3.png"><img src="docs/screenshots/img3.png" width="310" alt="Guest reporting form (mobile)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img4.png"><img src="docs/screenshots/img4.png" width="310" alt="Complaint tracking (mobile)"/></a></td>
</tr>
<tr><th>Sign in (mobile)</th><th>Citizen registration form (mobile)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img5.png"><img src="docs/screenshots/img5.png" width="310" alt="Sign in (mobile)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img6.png"><img src="docs/screenshots/img6.png" width="310" alt="Citizen registration form (mobile)"/></a></td>
</tr>
<tr><th>Administrator sign in (desktop)</th><th>Guest reporting form (desktop)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img7.png"><img src="docs/screenshots/img7.png" width="600" alt="Administrator sign in (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img8.png"><img src="docs/screenshots/img8.png" width="600" alt="Guest reporting form (desktop)"/></a></td>
</tr>
<tr><th>Complaint tracking (desktop)</th><th>Sign in (desktop)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img9.png"><img src="docs/screenshots/img9.png" width="600" alt="Complaint tracking (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img10.png"><img src="docs/screenshots/img10.png" width="600" alt="Sign in (desktop)"/></a></td>
</tr>
<tr><th>Citizen registration form (desktop)</th><th>Administrator sign in (mobile)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img11.png"><img src="docs/screenshots/img11.png" width="600" alt="Citizen registration form (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img12.png"><img src="docs/screenshots/img12.png" width="310" alt="Administrator sign in (mobile)"/></a></td>
</tr>
<tr><th>Complaint tracking result (mobile)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img45.png"><img src="docs/screenshots/img45.png" width="310" alt="Complaint tracking result (mobile)"/></a></td>
</tr>
</table>

</details>

### Citizen Workspace

<table>
<tr><th>Citizen dashboard (mobile)</th><th>Citizen reporting form (mobile)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img13.png"><img src="docs/screenshots/img13.png" width="310" alt="Citizen dashboard (mobile)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img14.png"><img src="docs/screenshots/img14.png" width="310" alt="Citizen reporting form (mobile)"/></a></td>
</tr>
</table>

<details>
<summary>More citizen workspace screens</summary>

<table>
<tr><th>My complaints (mobile)</th><th>Track a complaint (mobile)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img15.png"><img src="docs/screenshots/img15.png" width="310" alt="My complaints (mobile)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img16.png"><img src="docs/screenshots/img16.png" width="310" alt="Track a complaint (mobile)"/></a></td>
</tr>
<tr><th>Citizen map (mobile)</th><th>Waste guide (mobile)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img17.png"><img src="docs/screenshots/img17.png" width="310" alt="Citizen map (mobile)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img18.png"><img src="docs/screenshots/img18.png" width="310" alt="Waste guide (mobile)"/></a></td>
</tr>
<tr><th>Citizen account (mobile)</th><th>Citizen dashboard (desktop)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img19.png"><img src="docs/screenshots/img19.png" width="310" alt="Citizen account (mobile)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img20.png"><img src="docs/screenshots/img20.png" width="600" alt="Citizen dashboard (desktop)"/></a></td>
</tr>
<tr><th>Complaint details (mobile)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img44.png"><img src="docs/screenshots/img44.png" width="310" alt="Complaint details (mobile)"/></a></td>
</tr>
</table>

</details>

### Worker Workspace

<table>
<tr><th>Worker dashboard (desktop)</th><th>Worker dashboard (mobile)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img21.png"><img src="docs/screenshots/img21.png" width="600" alt="Worker dashboard (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img22.png"><img src="docs/screenshots/img22.png" width="310" alt="Worker dashboard (mobile)"/></a></td>
</tr>
</table>

<details>
<summary>More worker workspace screens</summary>

<table>
<tr><th>Assigned tasks (desktop)</th><th>Upload proof (desktop)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img23.png"><img src="docs/screenshots/img23.png" width="600" alt="Assigned tasks (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img24.png"><img src="docs/screenshots/img24.png" width="600" alt="Upload proof (desktop)"/></a></td>
</tr>
<tr><th>Task history (desktop)</th><th>Worker map (desktop)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img25.png"><img src="docs/screenshots/img25.png" width="600" alt="Task history (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img26.png"><img src="docs/screenshots/img26.png" width="600" alt="Worker map (desktop)"/></a></td>
</tr>
<tr><th>Worker reports (desktop)</th><th>Collection rounds (desktop)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img27.png"><img src="docs/screenshots/img27.png" width="600" alt="Worker reports (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img28.png"><img src="docs/screenshots/img28.png" width="600" alt="Collection rounds (desktop)"/></a></td>
</tr>
<tr><th>Worker help (desktop)</th><th>Worker account (mobile)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img29.png"><img src="docs/screenshots/img29.png" width="600" alt="Worker help (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img30.png"><img src="docs/screenshots/img30.png" width="310" alt="Worker account (mobile)"/></a></td>
</tr>
<tr><th>Task details (desktop)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img31.png"><img src="docs/screenshots/img31.png" width="600" alt="Task details (desktop)"/></a></td>
</tr>
</table>

</details>

### Administrator Workspace

<table>
<tr><th>City operations overview (desktop)</th><th>Complaint review (desktop)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img32.png"><img src="docs/screenshots/img32.png" width="600" alt="City operations overview (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img43.png"><img src="docs/screenshots/img43.png" width="600" alt="Complaint review (desktop)"/></a></td>
</tr>
</table>

<details>
<summary>More administrator workspace screens</summary>

<table>
<tr><th>Complaints (desktop)</th><th>Review queue (desktop)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img33.png"><img src="docs/screenshots/img33.png" width="600" alt="Complaints (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img34.png"><img src="docs/screenshots/img34.png" width="600" alt="Review queue (desktop)"/></a></td>
</tr>
<tr><th>Work orders (desktop)</th><th>Worker directory (desktop)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img35.png"><img src="docs/screenshots/img35.png" width="600" alt="Work orders (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img36.png"><img src="docs/screenshots/img36.png" width="600" alt="Worker directory (desktop)"/></a></td>
</tr>
<tr><th>Department directory (desktop)</th><th>Operations analytics (desktop)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img37.png"><img src="docs/screenshots/img37.png" width="600" alt="Department directory (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img38.png"><img src="docs/screenshots/img38.png" width="600" alt="Operations analytics (desktop)"/></a></td>
</tr>
<tr><th>Complaint reports (desktop)</th><th>Administrator settings (desktop)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img39.png"><img src="docs/screenshots/img39.png" width="600" alt="Complaint reports (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img40.png"><img src="docs/screenshots/img40.png" width="600" alt="Administrator settings (desktop)"/></a></td>
</tr>
<tr><th>Administrator account (desktop)</th><th>Administrator help (desktop)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img41.png"><img src="docs/screenshots/img41.png" width="600" alt="Administrator account (desktop)"/></a></td>
  <td valign="top"><a href="docs/screenshots/img42.png"><img src="docs/screenshots/img42.png" width="600" alt="Administrator help (desktop)"/></a></td>
</tr>
<tr><th>Activity and notes (desktop)</th></tr>
<tr>
  <td valign="top"><a href="docs/screenshots/img46.png"><img src="docs/screenshots/img46.png" width="600" alt="Activity and notes (desktop)"/></a></td>
</tr>
</table>

</details>

---

## 🚧 The Problem

Traditional civic complaint management systems often face several challenges.

| Challenge | Impact |
| :--- | :--- |
| 📋 Manual complaint registration | Time-consuming reporting process |
| 🔀 Incorrect departmental routing | Delayed complaint resolution |
| 📍 Inaccurate location information | Difficulty locating reported issues |
| 🔍 Limited complaint transparency | Citizens cannot track progress effectively |
| 📷 Unverified repair evidence | Reduced accountability |
| 🔒 Exposed personal information | Privacy and security concerns |
| 🏢 Fragmented communication | Poor coordination between departments |

---

## 💡 Our Solution

CivicPulse brings the entire complaint lifecycle into one unified platform.

<div align="center">

```mermaid
flowchart LR
    A["📱 Report"] --> B["🧠 Classify"]
    B --> C["📍 Route"]
    C --> D["🛠️ Repair"]
    D --> E["🔍 Review"]
    E --> F["✅ Confirm"]

    style A fill:#064e3b,color:#fff,stroke:#10b981
    style B fill:#065f46,color:#fff,stroke:#10b981
    style C fill:#047857,color:#fff,stroke:#10b981
    style D fill:#059669,color:#fff,stroke:#10b981
    style E fill:#047857,color:#fff,stroke:#10b981
    style F fill:#064e3b,color:#fff,stroke:#10b981
```

**One platform. One complaint lifecycle. Complete accountability.**

</div>

---

## ✨ Key Features

<table>
<tr>
<td width="50%" valign="top">

### 📱 Effortless Reporting

- Guest complaint submission
- Registered citizen accounts
- Mobile-first interface
- Photographic evidence
- Optional issue description
- Interactive location selection

</td>
<td width="50%" valign="top">

### 🧠 Intelligent Classification

- Local AI image classifier
- CLIP ViT-B/32 architecture
- ONNX-based CPU inference
- Image-based classification
- No paid AI API dependency
- Checksum-verified model assets

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 📍 Geospatial Routing

- PostgreSQL with PostGIS
- Ward-based jurisdiction matching
- Browser geolocation
- Manual coordinate selection
- OpenStreetMap integration
- Department-based worker eligibility

</td>
<td width="50%" valign="top">

### ⚙️ Complaint Management

- Departmental complaint queues
- Worker assignment
- Capacity-aware routing
- Complaint status timeline
- Administrative oversight
- Repair evidence review

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🔎 Transparent Tracking

- Unique complaint tracking numbers
- Public complaint status
- Department visibility
- Before-and-after photographs
- Citizen resolution confirmation
- Complaint reopening

</td>
<td width="50%" valign="top">

### 🛡️ Secure Infrastructure

- Role-based access control
- Private image storage
- Expiring evidence links
- TLS database connections
- Dedicated database runtime role
- Environment-based secret management

</td>
</tr>
</table>

---

## 👥 User Workspaces

CivicPulse provides dedicated experiences for four types of users.

| Workspace | Access | Responsibilities |
| :--- | :--- | :--- |
| 👤 **Guest** | No account required | Report issues, track complaints and confirm resolutions |
| 🏠 **Citizen** | Registered account | Submit complaints and manage personal reports |
| 🛠️ **Worker** | Authorized staff account | Receive assignments, perform repairs and submit evidence |
| 🛡️ **Administrator** | Privileged account | Oversee complaints, review repair evidence and manage resolution workflows |

### 👤 Guest & Citizen Portal

Designed to make civic reporting accessible without unnecessary complexity.

- Submit issues using a smartphone.
- Upload photographic evidence.
- Select the exact complaint location.
- Track complaint progress.
- Review repair evidence after approval.
- Confirm or reopen a complaint.

### 🛠️ Worker Portal

A dedicated operational workspace for municipal workers.

- Receive eligible complaint assignments.
- Access department-specific complaints.
- Review reported issue information.
- Perform assigned repair work.
- Submit resolution evidence.
- Update complaint progress.

### 🛡️ Administrator Portal

A centralized workspace for administrative oversight.

- Monitor civic complaints.
- Review complaint and assignment information.
- Oversee departmental operations.
- Review submitted repair evidence.
- Approve completed repair work.
- Maintain resolution accountability.

---

## 🔄 Complaint Lifecycle

```mermaid
flowchart TD
    A["👤 Guest / Citizen"] --> B["Submit Complaint"]
    B --> C["Upload Image & Select Location"]
    C --> D["Local AI Classification"]
    D --> E["Department & Ward Matching"]
    E --> F["Eligible Worker Assignment"]
    F --> G["Repair Work"]
    G --> H["Submit Repair Evidence"]
    H --> I{"Administrator Review"}
    I -->|Needs Correction| G
    I -->|Approved| J["Citizen Reviews Resolution"]
    J --> K{"Resolution Accepted?"}
    K -->|Yes| L["✅ Complaint Closed"]
    K -->|No| M["🔄 Complaint Reopened"]
    M --> E

    style A fill:#064e3b,color:#fff,stroke:#10b981
    style D fill:#047857,color:#fff,stroke:#10b981
    style I fill:#d97706,color:#fff,stroke:#f59e0b
    style K fill:#d97706,color:#fff,stroke:#f59e0b
    style L fill:#059669,color:#fff,stroke:#34d399
    style M fill:#b45309,color:#fff,stroke:#f59e0b
```

### Guest Tracking & Resolution

After successfully submitting a complaint, guests receive:

| Identifier | Purpose |
| :--- | :--- |
| 🔎 **Tracking Number** | View public complaint progress |
| 🔐 **Private Confirmation Key** | Access protected repair evidence and confirm or reopen the complaint |

> [!IMPORTANT]
> The private confirmation key must be kept secure. It provides access to protected complaint resolution actions.

---

## 🏗️ System Architecture

CivicPulse follows a modular, layered architecture that separates the presentation layer, application services, AI inference, authentication, and persistent storage.

```mermaid
flowchart TB
    subgraph CLIENT["🌐 Presentation Layer"]
        G["Guest Portal"]
        C["Citizen Portal"]
        W["Worker Portal"]
        A["Admin Portal"]
    end

    subgraph FRONTEND["⚛️ Frontend"]
        R["React + Vite"]
        P["API Client / Vite Proxy"]
        R --> P
    end

    subgraph BACKEND["⚡ Application Layer"]
        API["FastAPI"]
        AUTH["Authentication & Sessions"]
        CS["Complaint Services"]
        RT["Routing & Assignment"]
        RS["Resolution Services"]

        API --> AUTH
        API --> CS
        API --> RT
        API --> RS
    end

    subgraph AI["🧠 Intelligence Layer"]
        CLIP["CLIP ViT-B/32"]
        ONNX["ONNX CPU Inference"]
        CLIP --> ONNX
    end

    subgraph DATA["🗄️ Data & Storage Layer"]
        PG["PostgreSQL"]
        GIS["PostGIS"]
        ST["Private Image Storage"]
        SA["Supabase Auth"]
        PG --- GIS
    end

    G --> R
    C --> R
    W --> R
    A --> R
    P --> API

    CS --> CLIP
    CS --> PG
    CS --> ST
    RT --> GIS
    RT --> PG
    RS --> PG
    RS --> ST
    AUTH --> SA
    AUTH --> PG

    style FRONTEND fill:#064e3b,color:#fff,stroke:#10b981
    style BACKEND fill:#064e3b,color:#fff,stroke:#10b981
    style AI fill:#065f46,color:#fff,stroke:#34d399
    style DATA fill:#064e3b,color:#fff,stroke:#10b981
```

### Architectural Principles

| Principle | Implementation |
| :--- | :--- |
| Modularity | Independent frontend, backend and inference layers |
| Security | Role-based authorization and private evidence storage |
| Portability | Hosted and explicit local deployment profiles |
| Maintainability | Version-controlled database migrations |
| Cost efficiency | Local CPU-based AI inference |
| Accountability | Complaint status and repair review workflows |
| Privacy | Restricted database roles and protected image access |

---

## 🛠️ Technology Stack

<div align="center">

### Frontend

<img src="https://skillicons.dev/icons?i=react,vite,js,html,css&theme=dark" alt="Frontend Technologies"/>

### Backend & Database

<img src="https://skillicons.dev/icons?i=python,fastapi,postgres,supabase&theme=dark" alt="Backend Technologies"/>

### Development & Tooling

<img src="https://skillicons.dev/icons?i=git,github,vscode,powershell,npm&theme=dark" alt="Development Tools"/>

</div>

<br/>

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| Frontend | React | Interactive user interfaces |
| Build Tool | Vite | Frontend development and builds |
| Backend | FastAPI | REST API and application logic |
| Language | Python 3.11 | Backend and AI services |
| Database | PostgreSQL | Persistent application data |
| Geospatial Engine | PostGIS | Geographic and jurisdiction matching |
| Authentication | Supabase Auth | Hosted staff authentication |
| Hosted Storage | Supabase Storage | Private complaint photographs |
| AI Model | CLIP ViT-B/32 | Image classification |
| AI Runtime | ONNX | Local CPU inference |
| Maps | OpenStreetMap | Interactive geographic selection |
| Browser Testing | Playwright | End-to-end workflow testing |
| Backend Testing | Pytest | Automated backend testing |
| Automation | PowerShell | Installation and service management |

---

## 🧠 Artificial Intelligence

CivicPulse incorporates local image classification using the CLIP ViT-B/32 model.

Unlike solutions that depend entirely on commercial AI services, CivicPulse performs model inference locally on the CPU.

<div align="center">

![Model](https://img.shields.io/badge/Model-CLIP_ViT--B%2F32-059669?style=for-the-badge)
![Runtime](https://img.shields.io/badge/Runtime-ONNX-005CED?style=for-the-badge)
![Inference](https://img.shields.io/badge/Inference-Local_CPU-064E3B?style=for-the-badge)
![AI API](https://img.shields.io/badge/Paid_AI_API-Not_Required-10B981?style=for-the-badge)

</div>

### AI Processing Pipeline

```mermaid
flowchart LR
    A["📷 Input Image"] --> B["Preprocessing"]
    B --> C["CLIP Model"]
    C --> D["ONNX Inference"]
    D --> E["Classification"]
    E --> F["Complaint Services"]

    style A fill:#064e3b,color:#fff
    style C fill:#047857,color:#fff
    style D fill:#047857,color:#fff
    style F fill:#064e3b,color:#fff
```

### Model Characteristics

- Open-source model with an MIT license.
- Local CPU-based execution.
- No commercial AI API key required.
- Pinned model assets.
- SHA-256 checksum verification during setup.
- Integrated into the application backend.

> [!NOTE]
> AI classification assists the complaint management workflow. Model predictions may be incorrect, particularly for ambiguous or low-quality photographs. Administrative repair review and citizen confirmation remain important accountability mechanisms.

**Model repository:** [Xenova/clip-vit-base-patch32](https://huggingface.co/Xenova/clip-vit-base-patch32)

---

## 🗄️ Database & Security

CivicPulse uses PostgreSQL as its primary database and PostGIS for spatial operations.

### 🔐 Security Architecture

| Security Mechanism | Purpose |
| :--- | :--- |
| Role-based authorization | Restrict workspace and application access |
| Supabase Auth | Verify hosted staff identities |
| Application UUID mapping | Associate authenticated users with application roles |
| Dedicated PostgreSQL role | Restrict runtime database privileges |
| Row-level policies | Control application data access |
| TLS database connections | Protect hosted database communication |
| Private storage bucket | Prevent unrestricted image access |
| Expiring image links | Restrict temporary evidence access |
| Private confirmation keys | Protect guest resolution actions |
| Ignored environment files | Prevent accidental secret exposure |
| SHA-256 verification | Validate downloaded AI model assets |

### Database Runtime Role

The hosted deployment uses a dedicated PostgreSQL login:

```text
civicpulse_app
```

Its privileges are restricted to CivicPulse application tables and the schema access necessary for PostGIS.

The runtime-role migration creates the role without login access. A database operator must configure its login credentials separately.

### Private Image Storage

```text
complaint-images
```

Complaint photographs and repair evidence are stored privately rather than exposed through a public storage bucket.

### Deployment Profiles

| Capability | Hosted Profile | Local Profile |
| :--- | :--- | :--- |
| Database | Supabase PostgreSQL | Loopback PostgreSQL |
| Spatial operations | PostGIS | PostGIS |
| Staff authentication | Supabase Auth | App-managed accounts |
| Image storage | Private Supabase bucket | Private local storage |
| AI inference | Local CPU | Local CPU |
| Environment | `backend/.env` | `.runtime/local.env` |

> [!CAUTION]
> Never commit database credentials, signing secrets, private Supabase keys, demonstration passwords, or generated runtime environment files to GitHub.

---

## 🚀 Getting Started

### 01 — Prerequisites

Ensure the following software is installed before running CivicPulse.

| Requirement | Version / Details |
| :--- | :--- |
| 🐍 Python | 3.11 x64 |
| 🟢 Node.js | 22 or later |
| 🌐 Google Chrome | Installed |
| 🪟 Windows | PowerShell environment |
| 🔀 Git | Windows x64, required for initial local provisioning |
| ☁️ Supabase | Configured project for hosted deployment |

---

### 02 — Initial Setup

Open PowerShell from the CivicPulse root directory.

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

The default setup uses the hosted Supabase deployment profile.

---

### 03 — Environment Configuration

Configure the ignored environment file:

```text
backend/.env
```

The required hosted connection variables are:

```dotenv
DATABASE_URL=
SUPABASE_URL=
SUPABASE_PUBLISHABLE_KEY=
SUPABASE_SECRET_KEY=
```

Use the supplied environment template as a reference:

```text
backend/.env.example
```

Replace the placeholder values with the credentials from your designated Supabase project.

The setup process generates the application signing secret when creating the environment file.

#### Hosted Database Connection

1. Open your Supabase project.
2. Navigate to the **Connect** dialog.
3. Copy the appropriate PostgreSQL connection string.
4. Use the official **Session pooler** when IPv4 compatibility is required.
5. Configure the private `complaint-images` bucket.

The hosted preflight verifies:

- SSL database connectivity.
- Private image bucket availability.
- Supabase Auth endpoint connectivity.
- Selected application environment.

📖 [Supabase PostgreSQL Connection Guide](https://supabase.com/docs/guides/database/connecting-to-postgres)

---

### 04 — Provision Hosted Administrator

Provision or verify the demonstration administrator using:

```powershell
.\.venv\Scripts\python.exe .\scripts\provision_admin.py
```

Provide `DEMO_ADMIN_PASSWORD` privately to the script process or use the hidden interactive password prompt.

Use the designated development administrator account configured for this project.

The provisioning script requires the designated hosted project in development mode.

The administrator's linked application record grants the appropriate role.

---

### 05 — Start CivicPulse

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

The startup process checks the selected environment, launches project services, opens Google Chrome and prints the actual application URLs.

<div align="center">

### 🎉 You're ready to go!

<a href="https://civicpulse-smart-civic.vercel.app/">
<img src="https://img.shields.io/badge/OPEN_CIVICPULSE-059669?style=for-the-badge&logo=googlechrome&logoColor=white"/>
</a>
<a href="https://civicpulse-smart-api.vercel.app/docs">
<img src="https://img.shields.io/badge/API_DOCUMENTATION-064E3B?style=for-the-badge&logo=swagger&logoColor=white"/>
</a>

</div>

---

### 💻 Alternative: Local Development

To use the explicit local PostgreSQL/PostGIS profile instead of hosted Supabase:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Local
```

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1 -Local
```

The local profile uses:

- Loopback PostgreSQL database.
- PostGIS spatial operations.
- Local demonstration accounts.
- Private, expiring local image links.
- Local AI model inference.

### ⏹️ Stop Application Services

```powershell
powershell -ExecutionPolicy Bypass -File .\stop.ps1
```

Canonical startup scripts are located in `scripts/`. Root-level commands forward to these scripts.

---

## 🔑 Demonstration Accounts

### ☁️ Hosted Staff Accounts

Use the credentials configured for the corresponding Supabase Auth accounts.

| Role | Department |
| :--- | :--- |
| 🛡️ Administrator | All departments |
| 🛠️ Officer | Public Works |
| 🧹 Worker | Solid Waste Management |

Hosted staff can use `/login`. Administrators can also use `/admin/login`.

CivicPulse verifies the authenticated identity and opens the workspace associated with the matching application UUID and role.

Ordinary citizen registration and application-managed login IDs continue to use the existing password flow.

---

### 💻 Local Demonstration Accounts

| Role | Login ID |
| :--- | :--- |
| 🛡️ Administrator | `demo-admin` |
| 👤 Citizen | `demo-citizen` |
| 👤 Citizen | `demo-citizen-2` |
| 🧹 Waste Worker | `demo-waste` |
| 🛣️ Road Worker | `demo-roads` |
| 💧 Water Worker | `demo-water` |
| 🚰 Drainage Worker | `demo-drainage` |

The shared local demonstration password is generated during setup and stored privately in:

```text
.runtime/local.env
```

> [!WARNING]
> Demonstration accounts and demonstration routing must not be enabled unintentionally in a production environment.

### 🌱 Demonstration Dataset

The local database seed includes:

<div align="center">

| 🗺️ Synthetic Wards | 📋 Synthetic Complaints | 🧹 Waste Collection Records |
| :---: | :---: | :---: |
| **2** | **12** | **4** |

</div>

#### Example Demonstration Location

```text
Latitude:  12.9512
Longitude: 77.5563
Ward:      Central Demo Ward
```

A garbage complaint submitted at this location can be routed to `demo-waste` while the worker has available capacity.

### Hosted Demonstration Seeding

Use a database operator connection with the required seed privileges.

Set `DEMO_PASSWORD` privately, then execute:

```powershell
Push-Location backend
..\.venv\Scripts\python.exe -m app.seed
Pop-Location
```

For development-only guest demonstration routing:

```dotenv
GUEST_DEMO_MODE=true
```

The seed uses the real linked Supabase administrator for hosted review history.

The `--reset-passwords` option affects app-managed demonstration accounts.

---

## 🌐 Application Routes

The following URLs represent the default local service addresses.

| Service | Endpoint |
| :--- | :--- |
| 🏠 Public Homepage | [localhost:5173](http://localhost:5173) |
| 📝 Guest Reporting | [localhost:5173/report](http://localhost:5173/report) |
| 🔍 Complaint Tracking | [localhost:5173/track](http://localhost:5173/track) |
| 🔑 General Sign-in | [localhost:5173/login](http://localhost:5173/login) |
| 🛡️ Administrator Login | [localhost:5173/admin/login](http://localhost:5173/admin/login) |
| 🛠️ Worker Workspace | [localhost:5173/worker](http://localhost:5173/worker) |
| 👤 Citizen Workspace | [localhost:5173/citizen](http://localhost:5173/citizen) |
| ⚡ Backend API | [localhost:8000](http://localhost:8000) |
| 📚 Swagger API Documentation | [localhost:8000/docs](http://localhost:8000/docs) |

> [!TIP]
> Startup prints the actual URLs for the selected environment. Use those addresses if they differ from the defaults.

---

## 📁 Project Structure

```text
CivicPulse/
│
├── frontend/                     # React frontend
│   ├── src/                      # UI, layouts and API client
│   └── tests/                    # Playwright browser tests
│
├── backend/                      # FastAPI backend
│   ├── app/                      # API and application services
│   ├── tests/                    # Backend test suites
│   ├── .env.example              # Environment configuration template
│   └── .env                      # Private environment configuration
│
├── supabase/
│   └── migrations/               # Version-controlled database schema
│
├── scripts/                      # Operational automation
│   ├── provision_admin.py        # Hosted administrator provisioning
│   └── verify_browser_qa.py      # Browser result verification
│
├── docs/
│   ├── DATABASE_ARCHITECTURE.md
│   └── TEST_REPORT.md
│
├── .vscode/
│   └── settings.json             # Development environment settings
│
├── .runtime/                     # Generated private runtime files
├── .venv/                        # Python virtual environment
│
├── setup.ps1                     # Installation entry point
├── start.ps1                     # Application startup
├── stop.ps1                      # Application shutdown
├── LICENSE-CLIP.txt              # CLIP model license
└── README.md                     # Project documentation
```

Generated runtime directories and private environment files are excluded from source control or the configured project Explorer, as appropriate.

---

## 🧪 Testing & Quality Assurance

See the [CPU audit and operating notes](OPERATIONS.md) for local benchmarks, scheduler behavior, AI verification, release and rollback steps, and the 72-hour monitoring plan.

CivicPulse includes automated backend tests, frontend validation, browser workflow tests and database-level verification.

<div align="center">

![Pytest](https://img.shields.io/badge/Pytest-Backend_Testing-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-E2E_Testing-2EAD33?style=for-the-badge&logo=playwright&logoColor=white)
![ESLint](https://img.shields.io/badge/ESLint-Code_Quality-4B32C3?style=for-the-badge&logo=eslint&logoColor=white)

</div>

### Testing Strategy

| Test Layer | Coverage Area |
| :--- | :--- |
| Backend testing | Application services and backend functionality |
| Frontend linting | Static code quality |
| Production build | Frontend compilation |
| End-to-end testing | Guest, registered citizen and mobile browser workflows |
| Database verification | Persistence of completed browser test records |
| Hosted testing | Configured Supabase integration |
| Role testing | Hosted authentication and application role mapping |

### 01 — Select Local Test Environment

Start the local development profile before executing the test suites.

```powershell
$env:CIVICPULSE_ENV_FILE = (Resolve-Path .runtime\local.env).Path
```

### 02 — Backend Tests

```powershell
Push-Location backend
..\.venv\Scripts\python.exe -m pytest -q
Pop-Location
```

### 03 — Frontend Validation

```powershell
Push-Location frontend
npm.cmd run lint
npm.cmd run build
Pop-Location
```

### 04 — End-to-End Browser Tests

```powershell
Push-Location frontend
npm.cmd run test:e2e
Pop-Location
```

### 05 — Database Verification

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_browser_qa.py
```

The browser verifier checks both completed test records directly in PostgreSQL before removing their synthetic database rows and associated photo files.

### 06 — Hosted Integration Tests

Select the hosted environment and provide the required private configuration.

From the `backend` directory:

```powershell
pytest -q -rs tests/test_hosted.py
```

### 07 — Hosted Authentication & Role Tests

The following test suite combines real hosted authentication with temporary application role and assignment records in the local test database.

```text
tests/test_supabase_roles.py
```

Provide these variables privately:

```text
CIVICPULSE_LIVE_AUTH_PASSWORD
CIVICPULSE_LIVE_AUTH_ACCOUNTS
```

The account mapping uses a JSON object with the following keys:

```json
{
  "admin": "admin@example.com",
  "officer": "officer@example.com",
  "worker": "worker@example.com"
}
```

Temporary database records created by these tests are removed after testing.

> [!NOTE]
> Refer to the project test report for recorded results. The presence of a test suite does not independently establish that every test passes in every deployment.

---

## 📚 Documentation

Explore the technical documentation for a deeper understanding of CivicPulse.

| Document | Description |
| :--- | :--- |
| 🏗️ [Database Architecture](docs/DATABASE_ARCHITECTURE.md) | Database design and architectural details |
| 🧪 [Phase 2 Test Report](docs/TEST_REPORT.md) | Recorded testing and verification results |
| 🔧 [Environment Template](backend/.env.example) | Hosted environment configuration |
| 📜 [CLIP License](LICENSE-CLIP.txt) | AI model licensing information |
| ⚡ [API Documentation](http://localhost:8000/docs) | Interactive FastAPI documentation |

---

## 🌱 Project Vision

CivicPulse is designed around the belief that technology should make public services more accessible, transparent, and accountable.

<div align="center">

| 🏙️ Smarter Cities | 🤝 Empowered Citizens | 📈 Accountable Governance |
| :---: | :---: | :---: |
| Intelligent civic infrastructure | Accessible complaint reporting | Transparent resolution workflows |

</div>

By connecting citizens and civic authorities through a unified digital platform, CivicPulse aims to reduce communication gaps and encourage evidence-driven civic management.

---

## 🤝 Acknowledgements & Attribution

CivicPulse independently implements the documented workflows of [JanSetu-Swachh](https://github.com/p3iyanshu/JanSetu-Swachh), developed by Team JanSetu at Presidency University, Bengaluru, led by Priyanshu Choudhary.

The upstream repository listed no reuse license at the inspected commit.

### Third-Party Technologies

| Project | Contribution |
| :--- | :--- |
| [OpenAI CLIP](https://github.com/openai/CLIP) | Image classification model architecture |
| [Xenova CLIP](https://huggingface.co/Xenova/clip-vit-base-patch32) | ONNX-compatible model distribution |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | Geographic map data |
| [React](https://react.dev/) | Frontend framework |
| [FastAPI](https://fastapi.tiangolo.com/) | Backend framework |
| [PostgreSQL](https://www.postgresql.org/) | Relational database |
| [PostGIS](https://postgis.net/) | Geospatial database extension |
| [Supabase](https://supabase.com/) | Hosted database, authentication and storage |
| [Playwright](https://playwright.dev/) | Browser automation and testing |

The CLIP model is MIT-licensed. Its applicable license is available in [`LICENSE-CLIP.txt`](LICENSE-CLIP.txt).

Third-party components remain subject to their respective licenses.

---

<div align="center">

## 💚 Built for Better Communities

**CivicPulse — Smart Civic Issue Reporting & Resolution System**

*Report with ease. Resolve with accountability. Build a better tomorrow.*

<br/>

<img src="https://img.shields.io/badge/Made_with-Python_%26_React-059669?style=for-the-badge&logo=heart&logoColor=white"/>

<br/><br/>

<a href="#-table-of-contents">⬆ Back to Table of Contents</a>

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:064E3B,50:059669,100:34D399&height=120&section=footer" width="100%"/>

</div>
