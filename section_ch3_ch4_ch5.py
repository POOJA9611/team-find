# section_ch3_ch4_ch5.py

CH3_CH4_CH5_MD = r"""# CHAPTER 03
## SOFTWARE REQUIREMENTS SPECIFICATION

### 3.1 Users

#### 3.1.1 Student User
The Student User is the primary collaborator in the platform. Students interact with the application through standard web browsers to discover project ideas, manage their academic profile, specify verified technical competencies, create project proposals, find complementary teammates, and collaborate within team workspaces:
- **Registration & Status Tracking**: Prospective students register with their collegiate credentials (full name, email, register number/USN, department, semester, section, academic bio). Upon registration, the account is placed in `pending` status. Students can visit `/check-status` at any time to monitor their approval state.
- **Profile & Skill Management**: Once approved, students log in, update their bio and research interests, and add normalized technical skills (e.g., Python, Flask, React, SQL, Machine Learning).
- **Project Creation & Requirement Definition**: Students author project proposals specifying title, domain, conceptual description, problem statement, solution overview, maximum team capacity (e.g., 2 to 4 members), and distinct required technical skills.
- **Teammate Discovery**: Project owners access the `/find-teammates` console where candidates are automatically sorted by mathematical skill-match percentages and categorized with visual badges (*Excellent*, *Good*, *Partial*, *Low*).
- **Workspace Collaboration**: Confirmed project team members access `/projects/<id>/workspace` to create tasks, assign work to teammates, and transition tasks across Kanban columns (`to_do`, `in_progress`, `completed`).

#### 3.1.2 Institutional Administrator
The Institutional Administrator represents collegiate coordinators, department heads, or exam committee authorities responsible for institutional oversight, student vetting, and platform telemetry:
- **Account Governance**: Admins inspect pending student registrations via the executive dashboard (`/admin/dashboard`), review applicants' USNs and departmental affiliations, and approve or reject accounts with a single click.
- **Institutional Student Directory**: Inspects the comprehensive directory of enrolled students across all departments, tracking semester progress, registered skills, and active project affiliations.
- **Platform Telemetry & Metrics**: Reviews aggregated KPI cards displaying total approved students, pending account requests, total projects, and open projects, alongside the Student-Created Projects Overview table with live search and status filtering.

### Table 3.1: User Summary — Categories, Privileges, and Functional Interfaces

| User Role | Primary Web Interface | Access Privileges and Key System Responsibilities |
| :--- | :--- | :--- |
| **Student** | Student Portal (`/student/dashboard`, `/explore`, `/workspace`) | Register profile, manage normalized skills, submit project ideas, run Jaccard originality checks, discover peer projects without code exposure, invite teammates based on skill match %, track workspace tasks. |
| **Administrator** | Central Administration Console (`/admin/dashboard`) | Review pending student accounts, approve/decline registrations, view collegiate student directory, audit active projects, and monitor platform health telemetry. |

---

### 3.2 Use Case Diagram & Actor Hierarchy

The platform defines exactly two global actors interacting with twelve distinct, well-defined use cases:
- **Student Actor**: Interacts with UC1 through UC9 (Registration, Profile/Skills, Project Creation, Zero-Code Discovery, Teammate Matching, Invitations/Applications, Jaccard Similarity Checking, Workspace Kanban Tasks).
- **Administrator Actor**: Interacts with UC10 through UC12 (Account Decision/Approval, Student Directory Audit, Platform Telemetry Monitoring).

```mermaid
flowchart TD
    subgraph Actors
        Student["Student User"]
        Admin["Institutional Administrator"]
    end

    subgraph "Student Project Finder Platform"
        UC1["UC1: Register & Check Status"]
        UC2["UC2: Multi-Role Secure Login"]
        UC3["UC3: Manage Profile & Skills"]
        UC4["UC4: Create & Edit Projects"]
        UC5["UC5: Explore Projects (Zero-Code)"]
        UC6["UC6: Algorithmic Teammate Matching"]
        UC7["UC7: Send/Accept Team Invitations"]
        UC8["UC8: Run Jaccard Originality Check"]
        UC9["UC9: Manage Team Workspace & Tasks"]
        UC10["UC10: Approve/Decline Student Accounts"]
        UC11["UC11: Inspect Student Directory"]
        UC12["UC12: Audit Platform Metrics & Telemetry"]
    end

    Student --> UC1
    Student --> UC2
    Student --> UC3
    Student --> UC4
    Student --> UC5
    Student --> UC6
    Student --> UC7
    Student --> UC8
    Student --> UC9

    Admin --> UC2
    Admin --> UC10
    Admin --> UC11
    Admin --> UC12
```

**Figure 3.1: Use Case Diagram — Student Project Finder & Originality Checker**

---

### 3.3 Functional Requirements

#### FR-01: Student Registration & Approval Workflow
The system shall provide a registration portal (`/register`) enabling students to input legal name, college email, University Seat Number (USN), department, semester, section, and password. New accounts shall automatically initialize with `status = 'pending'` and `role = 'student'`. The system shall prevent unapproved accounts from logging in, displaying a clear notice advising them of pending administrative verification. The system shall provide a dedicated route (`/check-status`) allowing applicants to query their approval state in real time.

#### FR-02: Multi-Role Authentication & Access Control
The system shall implement secure session-based authentication supporting both student and administrator logins. Passwords shall be verified using cryptographic `scrypt` hashes generated via Werkzeug. The system shall enforce role-based route protection via Python decorators (`@student_required`, `@admin_required`), verifying role and status from the database on every protected request, redirecting unauthorized page visits, and returning HTTP 403 Forbidden for unauthorized API/mutation calls.

#### FR-03: Student Academic Profile & Normalized Skill Management
The system shall provide an academic profile portal (`/student/profile`) enabling students to edit their bio, semester, section, and research interests. The system shall support dynamic addition and deletion of technical skills stored as normalized records in `student_skills`. Added skills shall be canonicalized through alias normalization (e.g., "js" $\\rightarrow$ "JavaScript", "py" $\\rightarrow$ "Python") and enforce unique constraints per student.

#### FR-04: Project Proposal & Requirement Specification
The system shall allow approved students to author project proposals (`/projects/create`) specifying project title, domain (e.g., Web Development, Machine Learning, IoT, Data Science), detailed conceptual description, problem statement, solution overview, maximum team size (default 4), and distinct required skills. The creator shall automatically be assigned as project owner and first team member in `team_members`.

#### FR-05: Explore Projects & Zero-Source-Code Discovery
The system shall provide a searchable project discovery directory (`/explore`) supporting domain filtering and keyword search. In strict accordance with the Zero-Source-Code Exposure Policy, project detail pages (`/projects/<id>`) shall display project titles, domains, conceptual descriptions, problem statements, required skills, and current team rosters, while strictly omitting source code viewing, file repository links, or code download options.

#### FR-06: Mathematical Teammate Skill Matchmaker
The system shall provide a teammate recommendation engine (`/projects/<id>/find-teammates`) for project owners. For each eligible student in the institution, the system shall compute:

$$\\text{Match Percentage} = \\text{round}\\left( \\frac{\\text{Distinct Matched Required Skills}}{\\text{Total Distinct Required Skills}} \\times 100 \\right)$$

Candidates shall be classified and visually badged into *Excellent Match* (80%–100%), *Good Match* (60%–79%), *Partial Match* (40%–59%), and *Low Match* (<40%). The candidate roster shall automatically exclude the project owner, existing team members, and students with pending invitations.

#### FR-07: In-App Teammate Invitation & Application System
The system shall allow project owners to send formal team invitations with custom messages to eligible candidates. Invited students shall receive in-app notifications and have the option to accept or decline via `/invitations/received`. Conversely, students browsing projects can apply directly via `/projects/<id>/apply`. When an invitation or application is accepted, the system shall atomically add the student to `team_members` and close the project if maximum capacity is reached.

#### FR-08: Jaccard Repository & External Originality Checking & Academic Disclaimer
The system shall provide an idea similarity engine (`/originality` and `/projects/<id>/originality-check`). The engine shall tokenize proposed text into unique non-stopword tokens and compute the Jaccard similarity coefficient against all stored project records in the database, as well as query public GitHub open-source repositories (`api.github.com`) and generate relevant idea differentiation suggestions. Results shall categorize similarity as *High* ($\\ge 70\\%$), *Moderate* (40%–69%), or *Low* (<40%). Each result shall prominently feature the transparency disclaimer: *"Similarity percentages represent an estimate of textual overlap across project titles, descriptions, and technical stacks computed via Jaccard token metrics. Textual similarity is an advisory indicator, not proof of plagiarism, and low similarity does not guarantee worldwide uniqueness."*

#### FR-09: Team Workspace, Kanban Tasks & Team Finalization
The system shall provide project team members with a collaborative workspace (`/projects/<id>/workspace`). Members can create tasks with title, description, priority (`low`, `medium`, `high`), deadline, and assignee. Members can transition tasks between `to_do`, `in_progress`, and `completed`. The workspace shall dynamically compute and display the project completion progress percentage based on completed versus total tasks. Project owners can also access `/projects/<id>/finalize-team` to assign specialized team roles, allocate initial milestone tasks, and publish the project to participating students' profiles.

#### FR-10: Institutional Administrator Governance & Telemetry Dashboard
The system shall provide administrators with an executive dashboard (`/admin/dashboard`) displaying live platform metrics: total approved students, pending account requests, total projects, and open projects. The console shall enable administrators to filter student requests by status (`pending`, `approved`, `rejected`, `all`), approve or reject student accounts with one click, inspect the approved student roster, and search/filter the Student-Created Projects Overview across departments.

---

### 3.4 Non-Functional Requirements

#### NFR-01: Performance
- The backend shall respond to standard HTTP GET requests (browsing projects, loading dashboards, viewing profiles) within 100 milliseconds under normal operating loads.
- Jaccard similarity calculations against 500 stored project records shall execute in under 20 milliseconds by leveraging Python's native hash-set intersection algorithms.
- Teammate skill-matching computations for a project across 200 student candidate profiles shall execute in under 30 milliseconds.

#### NFR-02: Reliability & Fault-Tolerance
- The system shall implement an automated database failover mechanism in `db.py`. If MySQL Community Server is inactive or unreachable on port 3306, the application shall automatically initialize and route all queries to the local `student_project_finder.sqlite` database without crashing or displaying error traces to the user.
- Database mutation transactions shall utilize atomic commits with rollback on error, preventing orphan records in related tables (`team_members`, `project_required_skills`, `student_skills`).

#### NFR-03: Scalability
- The stateless WSGI architecture of Flask allows the application to be deployed across multiple worker processes behind a reverse proxy (e.g., Gunicorn or Nginx) with zero code modifications.
- Normalization of skill matrices across relational join tables (`student_skills`, `project_required_skills`) ensures minimal storage redundancy and fast query indexing even as student and project volumes grow.

#### NFR-04: Security & Privacy
- **Password Security**: Passwords must be hashed using industry-standard Scrypt (`werkzeug.security`) hashing; plain text credentials shall never be logged or stored.
- **SQL Injection Prevention**: All SQL queries executed through `DatabaseManager` must utilize parameterized prepared statements (`%s` in MySQL, `?` in SQLite); direct string concatenation in queries is strictly prohibited.
- **CSRF Defense**: All POST requests must include a cryptographically random session-bound CSRF token, rejecting mismatched or missing tokens with HTTP 403 Forbidden.
- **XSS Defense**: Jinja2 auto-escaping shall be strictly enabled for all user-generated content rendered in HTML templates.

#### NFR-05: Maintainability
- Codebase shall strictly adhere to PEP 8 Python formatting standards and modular design principles.
- Clean separation of concerns: `db.py` handles persistence, `config.py` manages environment tokens, `app.py` handles HTTP routing and algorithms, and Jinja2 templates isolate HTML structure from presentation logic.

#### NFR-06: Portability
- The application shall operate seamlessly on any host operating system supporting Python 3.10+, including Windows 10/11, macOS, and Linux distributions (Ubuntu/Debian/RHEL).
- Zero external build dependencies (no Node.js/NPM or webpack required) ensure immediate execution via `python app.py`.

#### NFR-07: Usability & Academic Integrity
- The user interface shall adhere to responsive design principles, providing clean readability across viewports ranging from 320px mobile screens to 1920px Full HD monitors.
- Strict enforcement of the Zero-Source-Code Exposure Policy guarantees that student conceptual discovery never degrades into unauthorized code sharing or plagiarism.

---

# CHAPTER 04
## SYSTEM DESIGN

### 4.1 System Perspective
The **Student Project Finder & Originality Checker** is architected as an enterprise three-tier client-server system designed for academic institutions. The architecture decouples client presentation, business logic orchestration, and relational data persistence:

1. **Presentation Tier (Client Layer)**:
Operates entirely inside standard modern web browsers. Built with semantic HTML5 elements, responsive CSS3 utilizing Deep Indigo (`#29265B`) tokens and CSS Grid/Flexbox layouts, and Vanilla JavaScript (ES13). It communicates with the application server over standard HTTP/1.1 or HTTP/2 protocols, rendering server-generated HTML pages with dynamic DOM interactivity.

2. **Application Tier (Business Logic Layer)**:
Powered by **Python 3.12** running the **Flask WSGI** framework. This layer encapsulates all core business rules:
- Route dispatching and request/response lifecycle handling.
- Session authentication and role-based access control decorators (`@student_required`, `@admin_required`).
- The **Jaccard Word-Token Similarity Engine** with stopword filtering.
- The **Teammate Skill Matchmaker Engine** with canonical skill normalization.
- The **Kanban Task State Transition Engine** and notification dispatcher.

3. **Persistence Tier (Data Storage Layer)**:
Consists of the dual-engine database subsystem managed by `db.py`:
- **Primary Database**: **MySQL Community Server 8.0**, enforcing relational integrity, foreign key cascades, and InnoDB transactional ACID guarantees.
- **Automated Fallback**: **SQLite3**, activated automatically if MySQL is unavailable, allowing uninterrupted developer testing, evaluation, and local demonstrations.

```
┌────────────────────────────────────────────────────────────────────────┐
│                        PRESENTATION TIER (CLIENT)                      │
│  ┌─────────────────────────┐  ┌─────────────────┐  ┌────────────────┐  │
│  │ Semantic HTML5 Document │  │ Responsive CSS3 │  │   Vanilla JS   │  │
│  │ Jinja2 Server-Rendered  │  │   Deep Indigo   │  │ Async & CSRF   │  │
│  └─────────────────────────┘  └─────────────────┘  └────────────────┘  │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ HTTP Requests / Session Cookies
┌───────────────────────────────────▼────────────────────────────────────┐
│                    APPLICATION TIER (PYTHON 3.12 FLASK)                │
│  ┌──────────────────────────────┬───────────────────────────────────┐  │
│  │ Multi-Role Routing & Auth    │ Project Discovery & Zero-Code View│  │
│  ├──────────────────────────────┼───────────────────────────────────┤  │
│  │ Jaccard Similarity Engine    │ Mathematical Skill Matchmaker     │  │
│  ├──────────────────────────────┼───────────────────────────────────┤  │
│  │ Workspace Kanban Controller  │ Administrative Governance Console │  │
│  └──────────────────────────────┴───────────────────────────────────┘  │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ Parameterized SQL / PyMySQL
┌───────────────────────────────────▼────────────────────────────────────┐
│                   PERSISTENCE TIER (DUAL-ENGINE DATABASE)              │
│  ┌─────────────────────────────────┐   ┌─────────────────────────────┐ │
│  │   MySQL 8.0 (Primary Storage)   │◄─►│   SQLite3 (Auto-Fallback)   │ │
│  │   InnoDB Engine, utf8mb4        │   │   Zero-Config Local SQLite  │ │
│  └─────────────────────────────────┘   └─────────────────────────────┘ │
└────────────────────────────────────────────────────────────────────────┘
```

**Figure 4.2: High-Level Three-Tier Architecture & Persistence Fallback Engine**

---

### 4.2 Context Diagram & High-Level System Architecture

The context diagram illustrates the system boundaries, external human actors (Students and Administrators), and the bidirectional data flows exchanged with the **Student Project Finder & Originality Checker**:

```mermaid
flowchart LR
    Student["Student User"]
    Admin["Institutional Administrator"]
    System["Student Project Finder & Originality Checker System"]

    Student -- "1. Submit Registration (USN, Dept, Bio)" --> System
    Student -- "2. Manage Normalized Skills" --> System
    Student -- "3. Author Project Proposals & Required Skills" --> System
    Student -- "4. Submit Concept for Jaccard Originality Check" --> System
    Student -- "5. Browse Projects (Zero Code Download)" --> System
    Student -- "6. Send/Accept Teammate Invitations" --> System
    Student -- "7. Manage Kanban Tasks in Team Workspace" --> System

    System -- "A. Registration Approval Status Feedback" --> Student
    System -- "B. Jaccard Similarity % & Disclaimer Report" --> Student
    System -- "C. Ranked Teammates with Match % Badges" --> Student
    System -- "D. Real-Time In-App Notifications" --> Student

    Admin -- "1. Secure Admin Authentication" --> System
    Admin -- "2. Review Pending Student Dossiers" --> System
    Admin -- "3. Approve / Decline Student Accounts" --> System
    Admin -- "4. Audit Departmental Student Directory" --> System

    System -- "E. Platform Telemetry & Metric Overview" --> Admin
    System -- "F. Departmental Registration Queues" --> Admin
```

**Figure 4.1: Context Diagram — System Boundaries and External Actor Data Flows**

---

# CHAPTER 05
## DETAILED DESIGN

### 5.1 Sequence Diagrams

#### 5.1.1 Sequence Diagram: Student Registration & Admin Vetting Flow
This sequence diagram illustrates the chronological message exchange between a prospective student, the client browser, the Flask backend, the database persistence layer, and the administrator during registration and account approval:

```mermaid
sequenceDiagram
    autonumber
    actor Student as Student Applicant
    participant Browser as Web Browser (Client)
    participant Flask as Flask App (app.py)
    participant DB as Database (db.py)
    actor Admin as Administrator

    Student->>Browser: Enters Registration Details (USN, Email, Dept, Bio)
    Browser->>Flask: POST /register (Form Data + CSRF Token)
    Flask->>Flask: Validate fields, hash password with Scrypt
    Flask->>DB: INSERT INTO users (role='student', status='pending')
    Flask->>DB: INSERT INTO student_profiles (USN, department, bio)
    DB-->>Flask: Account created successfully (ID: 101)
    Flask-->>Browser: Redirect with flash "Registration submitted successfully"
    
    Note over Student, Browser: Student visits /check-status to monitor approval
    Student->>Browser: Enters email at /check-status
    Browser->>Flask: GET /check-status?email=student@college.edu
    Flask->>DB: SELECT status FROM users WHERE email=?
    DB-->>Flask: status = 'pending'
    Flask-->>Browser: Render Pending Card "Awaiting Admin Approval"

    Admin->>Browser: Admin logs in at /admin/login
    Browser->>Flask: POST /admin/login (admin@college.edu, password)
    Flask->>Flask: Verify credentials & set session['role'] = 'admin'
    Flask->>DB: SELECT * FROM users WHERE status='pending'
    DB-->>Flask: Return pending student list
    Flask-->>Browser: Render Admin Dashboard with pending queue
    
    Admin->>Browser: Clicks "Approve" for Student ID 101
    Browser->>Flask: POST /admin/accounts/101/decide (decision='approve')
    Flask->>DB: UPDATE users SET status='approved' WHERE id=101
    Flask->>DB: INSERT INTO notifications ("Your account has been approved")
    DB-->>Flask: Record updated
    Flask-->>Browser: Flash "Account approved successfully"
```

**Figure 5.1: Sequence Diagram — Student Registration & Admin Approval Workflow**

---

#### 5.1.2 Sequence Diagram: Project Originality Checking Flow
This sequence diagram illustrates the step-by-step process of evaluating a proposed project concept against stored records using Jaccard word-token similarity:

```mermaid
sequenceDiagram
    autonumber
    actor Student as Student User
    participant Browser as Web Browser
    participant Flask as Flask Engine (app.py)
    participant Tokenizer as Tokenizer & Stopword Engine
    participant DB as Database (MySQL/SQLite)

    Student->>Browser: Enters Proposed Title & Conceptual Description
    Browser->>Flask: POST /originality (title, description, CSRF)
    Flask->>Tokenizer: tokenize_text(title + " " + description)
    Tokenizer->>Tokenizer: Regex [a-z0-9]+, remove stopwords, deduplicate
    Tokenizer-->>Flask: Set of clean input tokens A
    
    Flask->>DB: SELECT id, title, description FROM projects
    DB-->>Flask: All stored project records
    
    loop For each stored project B
        Flask->>Tokenizer: tokenize_text(project_B_text)
        Tokenizer-->>Flask: Set of stored tokens B
        Flask->>Flask: Calculate J(A, B) = |A ∩ B| / |A ∪ B|
        Flask->>Flask: Track highest similarity score and closest match
    end
    
    Flask->>Flask: Determine category: High (>=70%), Moderate (40-69%), Low (<40%)
    Flask->>DB: INSERT INTO originality_checks (highest_similarity, status)
    DB-->>Flask: Recorded check ID
    Flask-->>Browser: Render Originality Report with Match %, closest project & Academic Disclaimer
```

**Figure 5.2: Sequence Diagram — Jaccard Originality Checking & Similarity Matching Flow**

---

### 5.2 Collaboration Diagrams

The collaboration diagram illustrates the structural object relationships and numbered method call sequences between the `ProjectController`, `SkillMatcher`, `DatabaseManager`, and `NotificationEngine` during teammate discovery and invitation dispatch:

```
  ┌──────────────────────────────────────────────────────────────┐
  │                   1: get_project_skills(id)                  │
  │  ┌──────────────────┐               ┌─────────────────────┐  │
  │  │ ProjectController│──────────────►│   DatabaseManager   │  │
  │  └────────┬─────────┘               └──────────┬──────────┘  │
  │           │                                    │             │
  │           │ 2: compute_matches(req, candidates)│             │
  │           ▼                                    ▼             │
  │  ┌──────────────────┐               ┌─────────────────────┐  │
  │  │   SkillMatcher   │               │ StudentProfileStore │  │
  │  └────────┬─────────┘               └──────────▲──────────┘  │
  │           │                                    │             │
  │           │ 3: rank_candidates(match_ratio)    │             │
  │           ▼                                    │             │
  │  ┌──────────────────┐ 4: create_invitation()   │             │
  │  │ InvitationEngine ├──────────────────────────┘             │
  │  └────────┬─────────┘                                        │
  │           │ 5: dispatch_notification()                       │
  │           ▼                                                  │
  │  ┌──────────────────┐                                        │
  │  │NotificationEngine│                                        │
  │  └──────────────────┘                                        │
  └──────────────────────────────────────────────────────────────┘
```

**Figure 5.3: Collaboration Diagram — Teammate Skill Matching & Invitation Flow**

---

### 5.3 Activity Diagrams

The activity diagram depicts the full lifecycle of a student project from initial conception, originality verification, team assembly, invitation response, and workspace task milestone tracking:

```mermaid
flowchart TD
    Start([Start: Student Logs In]) --> Ideation[Formulate Project Idea]
    Ideation --> RunOrigCheck[Run Jaccard Originality Check]
    RunOrigCheck --> OrigResult{Similarity >= 70%?}
    
    OrigResult -- "Yes (High Duplicate)" --> Pivot[Review Closest Project & Pivot Idea]
    Pivot --> Ideation
    
    OrigResult -- "No (< 70% Original)" --> CreateProj[Create Project & Define Required Skills]
    CreateProj --> FindTeam[Open Find Teammates Module]
    FindTeam --> AlgorithmicMatch[Engine Calculates Skill Match % for all Candidates]
    AlgorithmicMatch --> SendInvite[Send Invitation to High-Match Candidates]
    
    SendInvite --> InviteDecision{Candidate Decision?}
    InviteDecision -- "Rejected" --> FindTeam
    InviteDecision -- "Accepted" --> AddMember[Atomically Add Member to Team Roster]
    
    AddMember --> CapCheck{Team Capacity Reached?}
    CapCheck -- "No" --> FindTeam
    CapCheck -- "Yes" --> FinalizeTeam[Finalize Team Roster & Close Project]
    
    FinalizeTeam --> Workspace[Access Collaborative Team Workspace]
    Workspace --> CreateTasks[Create Milestone Tasks with Deadlines & Assignees]
    CreateTasks --> TransitionTask[Transition Tasks: To Do -> In Progress -> Completed]
    TransitionTask --> ProgressComplete{All Tasks Completed?}
    ProgressComplete -- "No" --> TransitionTask
    ProgressComplete -- "Yes" --> FinishProject([Project Ready for Final Academic Submission])
```

**Figure 5.4: Activity Diagram — End-to-End Project Creation, Team Finalization & Task Tracking**

---

### 5.4 Database Design & ER Diagram

The database schema is fully normalized to Third Normal Form (3NF), decoupling users, profiles, individual skills, projects, team rosters, tasks, invitations, and originality checks into 13 dedicated tables. Foreign key constraints enforce referential integrity with cascading deletions on primary entities.

```mermaid
erDiagram
    USERS ||--|| STUDENT_PROFILES : "has profile"
    USERS ||--o{ STUDENT_SKILLS : "possesses"
    USERS ||--o{ PROJECTS : "owns"
    USERS ||--o{ TEAM_MEMBERS : "belongs to"
    USERS ||--o{ INVITATIONS : "sends/receives"
    USERS ||--o{ NOTIFICATIONS : "receives"
    USERS ||--o{ TASKS : "assigned"
    
    PROJECTS ||--o{ PROJECT_REQUIRED_SKILLS : "requires"
    PROJECTS ||--o{ TEAM_MEMBERS : "comprises"
    PROJECTS ||--o{ TASKS : "contains"
    PROJECTS ||--o{ INVITATIONS : "generates"
    PROJECTS ||--o{ PROJECT_APPLICATIONS : "receives"
    PROJECTS ||--o{ PROJECT_ORIGINALITY_CHECKS : "evaluated by"

    USERS {
        int id PK
        string email UK
        string register_number UK
        string password_hash
        string role "student | admin"
        string status "pending | approved | rejected"
        datetime created_at
    }

    STUDENT_PROFILES {
        int id PK
        int user_id FK
        string name
        string department
        int semester
        string section
        text bio
        text interests
    }

    STUDENT_SKILLS {
        int id PK
        int user_id FK
        string skill_name
    }

    PROJECTS {
        int id PK
        int owner_id FK
        string title
        string domain
        text description
        int max_members
        string status "open | closed"
        boolean is_published
    }

    PROJECT_REQUIRED_SKILLS {
        int id PK
        int project_id FK
        string skill_name
    }

    TEAM_MEMBERS {
        int id PK
        int project_id FK
        int student_id FK
        string role
        datetime joined_at
    }

    TASKS {
        int id PK
        int project_id FK
        string title
        text description
        int assigned_to FK
        string status "to_do | in_progress | completed"
        string priority "low | medium | high"
        date deadline
    }

    PROJECT_ORIGINALITY_CHECKS {
        int id PK
        int project_id FK
        int checked_by FK
        float highest_similarity
        int closest_project_id FK
        string similarity_category
        datetime created_at
    }
```

**Figure 5.5: Entity-Relationship (ER) Diagram — Normalized Relational Database Schema**

---

### Table 5.1: Database Schema — Data Dictionary Across 8 Core Tables (of 13 Schema Tables)

| Table Name | Column Name | Data Type | Constraints & Key Attributes | Purpose and Description |
| :--- | :--- | :--- | :--- | :--- |
| `users` | `id` | INT | PRIMARY KEY, AUTO_INCREMENT | Unique internal identifier for every user account |
| &nbsp; | `email` | VARCHAR(255) | UNIQUE, NOT NULL | Institutional email address used as sign-in username |
| &nbsp; | `register_number` | VARCHAR(100) | UNIQUE, NULLABLE | Official College Register Number / USN of student |
| &nbsp; | `password_hash` | VARCHAR(255) | NOT NULL | Salted cryptographic password hash (`scrypt` via Werkzeug) |
| &nbsp; | `role` | ENUM | NOT NULL, DEFAULT 'student' | System role: `'student'` or `'admin'` |
| &nbsp; | `status` | ENUM | NOT NULL, DEFAULT 'pending' | Account review status: `'pending'`, `'approved'`, `'rejected'` |
| `student_profiles` | `id` | INT | PRIMARY KEY, AUTO_INCREMENT | Unique profile record identifier |
| &nbsp; | `user_id` | INT | FOREIGN KEY -> `users(id)` | Cascading reference linking profile to user account |
| &nbsp; | `name` | VARCHAR(255) | NOT NULL | Full legal name of student |
| &nbsp; | `department` | VARCHAR(255) | NOT NULL | Department name (e.g., Computer Science & Engineering) |
| &nbsp; | `semester` | INT | NOT NULL, DEFAULT 1 | Current academic semester (1 through 8) |
| &nbsp; | `section` | VARCHAR(50) | DEFAULT '' | Academic class section (e.g., A, B, C) |
| &nbsp; | `bio` | TEXT | NULLABLE | Student biography, research focus, and background |
| `student_skills` | `id` | INT | PRIMARY KEY, AUTO_INCREMENT | Unique skill mapping record identifier |
| &nbsp; | `user_id` | INT | FOREIGN KEY -> `users(id)` | Cascading reference to student |
| &nbsp; | `skill_name` | VARCHAR(100) | NOT NULL, UNIQUE(user_id, skill) | Canonical normalized skill name (e.g., Python, Flask) |
| `projects` | `id` | INT | PRIMARY KEY, AUTO_INCREMENT | Unique project entity identifier |
| &nbsp; | `owner_id` | INT | FOREIGN KEY -> `users(id)` | Student creator and lead administrator of the project |
| &nbsp; | `title` | VARCHAR(255) | NOT NULL | Official academic project title |
| &nbsp; | `domain` | VARCHAR(100) | NOT NULL | Project specialization domain (e.g., AI/ML, Web, IoT) |
| &nbsp; | `description` | TEXT | NOT NULL | Comprehensive conceptual synopsis and problem overview |
| &nbsp; | `max_members` | INT | NOT NULL, DEFAULT 4 | Maximum allowed team member capacity |
| &nbsp; | `status` | ENUM | NOT NULL, DEFAULT 'open' | Team status: `'open'` (recruiting) or `'closed'` (full) |
| `project_required_skills`| `id` | INT | PRIMARY KEY, AUTO_INCREMENT | Unique requirement record identifier |
| &nbsp; | `project_id` | INT | FOREIGN KEY -> `projects(id)` | Cascading reference to parent project |
| &nbsp; | `skill_name` | VARCHAR(100) | NOT NULL, UNIQUE(project_id, skill) | Normalized technical skill required for project completion |
| `team_members` | `id` | INT | PRIMARY KEY, AUTO_INCREMENT | Unique membership record identifier |
| &nbsp; | `project_id` | INT | FOREIGN KEY -> `projects(id)` | Associated project reference |
| &nbsp; | `student_id` | INT | FOREIGN KEY -> `users(id)` | Enrolled student team member reference |
| &nbsp; | `role` | VARCHAR(100) | NOT NULL, DEFAULT 'Member' | Team role (e.g., Owner, Full-Stack Dev, ML Engineer) |
| `tasks` | `id` | INT | PRIMARY KEY, AUTO_INCREMENT | Unique task identifier |
| &nbsp; | `project_id` | INT | FOREIGN KEY -> `projects(id)` | Associated project workspace |
| &nbsp; | `title` | VARCHAR(255) | NOT NULL | Task summary / action item title |
| &nbsp; | `assigned_to` | INT | FOREIGN KEY -> `users(id)` | Student member assigned to complete the task |
| &nbsp; | `status` | ENUM | NOT NULL, DEFAULT 'to_do' | Kanban column state: `'to_do'`, `'in_progress'`, `'completed'` |
| &nbsp; | `priority` | ENUM | NOT NULL, DEFAULT 'medium' | Urgency priority: `'low'`, `'medium'`, `'high'` |
| `invitations` | `id` | INT | PRIMARY KEY, AUTO_INCREMENT | Unique invitation transaction record identifier |
| &nbsp; | `project_id` | INT | FOREIGN KEY -> `projects(id)` | Project to which candidate is being invited |
| &nbsp; | `sender_id` | INT | FOREIGN KEY -> `users(id)` | Project owner initiating the invitation |
| &nbsp; | `recipient_id` | INT | FOREIGN KEY -> `users(id)` | Candidate student receiving the invitation |
| &nbsp; | `status` | ENUM | NOT NULL, DEFAULT 'pending' | Invitation state: `'pending'`, `'accepted'`, `'rejected'` |
"""
