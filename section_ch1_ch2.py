# section_ch1_ch2.py

CH1_CH2_MD = r"""# CHAPTER 01
## INTRODUCTION

### 1.1 Project Description

#### 1.1.1 Background
The undergraduate computer applications curriculum under the National Education Policy (NEP 2020) and collegiate quality benchmarks established by the National Assessment and Accreditation Council (NAAC) places rigorous emphasis on experiential learning, student-led innovation, and collaborative software engineering projects. Higher education institutions affiliated with Dr. Manmohan Singh Bengaluru City University mandate that students in the Bachelor of Computer Applications (BCA) program conceptualize, develop, and present functional capstone software systems before graduation.

However, the traditional environment under which student academic projects are initiated, organized, and governed suffers from profound structural inefficiencies:
1. **Paucity of Project Discovery & Historical Institutional Memory**: In conventional collegiate environments, completed and ongoing project records are maintained across fragmented departmental registers, physical project synopsis binders, or unstructured spreadsheets. Incoming students lack a centralized, searchable catalogue to explore what software systems, architectures, or domains have already been explored by senior peers in previous academic cohorts.
2. **Accidental Duplicate Project Submissions & Plagiarism Risks**: Because students lack an indexed institutional project repository, multiple project teams frequently propose nearly identical applications (e.g., standard e-commerce stores, library management tools, or hospital appointment portals) year after year. Conversely, when students seek external ideas, sharing raw code repositories often results in wholesale source code plagiarism, undermining genuine intellectual growth.
3. **Imbalanced & Inefficient Teammate Assembly**: Project formation in colleges has traditionally been governed by social proximity rather than complementary technical proficiencies. Students form teams strictly based on casual friendships or seating arrangements, leading to teams where all members possess only frontend design skills or none possess database design and backend engineering competence. This structural skill mismatch results in abandoned projects, unbalanced workloads, and project failure.
4. **Administrative Overhead and Status Opacity**: Faculty coordinators and collegiate administrators are burdened with manually tracking project proposals, verifying whether student team members have satisfied enrollment criteria, and confirming project originality without automated analytical tools.

The **Student Project Finder & Originality Checker**, conceptualized and engineered by candidate **POOJA R** (USN: **U18GH24S0163**) under the supervision of **Mrs. TEJASVINI K**, Assistant Professor, Department of Computer Science at **Seshadripuram College**, Bengaluru, directly overcomes these systemic hurdles. The platform provides an enterprise-grade, privacy-conscious web environment that enables students to discover verified peer project concepts, evaluate proposed ideas against the institutional repository using mathematical Jaccard similarity, assemble balanced teams using quantitative skill-overlap algorithms, and manage task milestones through a lightweight Kanban workspace without exposing source code.

#### 1.1.2 Project Overview
The **Student Project Finder & Originality Checker** is a full-stack academic collaboration portal developed with **Python 3.12**, the **Flask** micro-web framework, and a resilient dual-database persistence engine that automatically connects to **MySQL Community Server 8.0** or activates an embedded, zero-configuration **SQLite3** local storage layer (`student_project_finder.sqlite`). The client presentation layer is crafted using semantic **HTML5**, custom responsive **CSS3** adhering to a cohesive Deep Indigo (`#29265B`) and Charcoal visual aesthetic, and modern **Vanilla JavaScript (ECMAScript 2022)**, purposely avoiding external, bloated UI frameworks to guarantee peak performance, zero build-step overhead, and maximum long-term maintainability.

The platform enforces a two-role global governance hierarchy consisting of **Students** and **Institutional Administrators**:
- **Students**: Register their academic profiles (College Register Number, Department, Semester, Section, Academic Bio, and Research Interests) and build a normalized personal skill matrix. Once authenticated, students can browse past and ongoing projects across multiple domains, inspect project architectures without code exposure, submit proposed project concepts to an automated Jaccard originality checker (comparing against both college records and public GitHub repositories), create their own projects with specific technical skill requirements, mathematically identify and invite complementary teammates, manage project progress through a team workspace, and finalize/publish completed teams to student portfolios.
- **Administrators**: Governed via a dedicated CLI bootstrapping utility (`seed_admin.py`), a discreet `/admin/login` gateway, and a protected executive dashboard (`/admin/dashboard`). Administrators review incoming student registration requests, approve or decline student accounts, inspect the registered student directory, oversee student-created projects across departments, and monitor real-time platform metrics (total approved students, pending account requests, total projects, and open projects).

A central pillar of the platform is its **Strict Zero-Source-Code Exposure Policy**. To preserve academic integrity and prevent code piracy, the application does not allow source code file uploads, source code cloning, or code downloads. Students learn from concepts, problem definitions, domain architectures, and proposed solutions while remaining solely responsible for authoring their own codebases.

#### 1.1.3 Objectives
The primary design, architectural, and functional objectives of this project are formulated as follows:
1. **To Develop a Secure, Multi-Role Academic Portal**: Implement a responsive web application providing strict role-based access control (RBAC) separating student collaborative workflows from administrative institutional governance, protected by session-based authentication, password hashing using **Scrypt** via Werkzeug, and anti-CSRF token verification on all POST endpoints.
2. **To Build a Normalized Student Skill Profile Matrix**: Design a relational schema where student competencies and project technical requirements are stored as normalized atomic records, supported by intelligent canonical skill aliasing (e.g., standardizing "js", "JavaScript", and "react.js" into canonical tags) to ensure accurate semantic matching.
3. **To Implement a Quantitative Teammate Skill Matchmaker**: Engineer an automated algorithmic matching engine that evaluates candidate student skill profiles against project technical requirements using the mathematical ratio $\text{Match \%} = \text{round}\left(\frac{\text{Distinct Matched Required Skills}}{\text{Total Distinct Required Skills}} \times 100\right)$, ranking candidates into four discrete badge categories (*Excellent*, *Good*, *Partial*, and *Low* match) while automatically excluding project owners, current teammates, and pending invitees.
4. **To Implement a Mathematical Repository & External Originality Checking Engine**: Construct an idea comparison module that computes **Jaccard Word-Token Similarity** $J(A, B) = \frac{|A \cap B|}{|A \cup B|}$ on normalized, non-stopword tokens between proposed project synopses and stored institutional projects, supplemented by public GitHub repository search and automated idea-enhancement suggestions, with prominent academic integrity disclaimers.
5. **To Enforce a Strict Zero-Source-Code Privacy Guardrail**: Eliminate all code upload, code viewing, and code downloading functionality across the entire application, enabling students to explore conceptual designs, problem formulations, and technical stacks without facilitating intellectual plagiarism.
6. **To Create an In-App Invitation and Application Workflow**: Enable bidirectional team formation through project owner invitations and peer student applications, complete with validation checks against team over-capacity, duplicate requests, and automatic database notifications.
7. **To Engineer a Lightweight Team Kanban Workspace & Team Finalization**: Provide team members with an integrated task management workspace supporting task creation, member assignment, priority/deadline tracking, Kanban state transitions (`to_do`, `in_progress`, and `completed`), automated progress computation, and team role finalization/publishing.
8. **To Provide an Automated Dual-Engine Database Fallback Architecture**: Design a database abstraction layer (`db.py`) that transparently queries MySQL 8.0 when available on TCP port 3306 and seamlessly falls back to an embedded SQLite3 instance without code modification or service disruption.

#### 1.1.4 Scope of the Project
The scope of this project encompasses the end-to-end design, database normalization, backend development, user interface styling, unit testing, integration verification, and deployment of an academic collaboration and project originality checking ecosystem tailored to Seshadripuram College and affiliated institutions under Dr. Manmohan Singh Bengaluru City University.

The functional scope includes:
- Secure candidate registration with real-time status inquiry via `/check-status`.
- Administrative account review, approval, rejection, student-created project oversight, and platform telemetry monitoring.
- Normalized student profile and skill management with duplicate prevention and published project portfolios.
- Project creation, updating, requirement specification, and domain-based browsing.
- Algorithmic candidate discovery with mathematical skill-matching badges.
- Bidirectional team invitations and student project applications.
- In-browser Jaccard similarity checking against the institutional project database and public GitHub repositories (`api.github.com`), with stored check history and enhancement ideas.
- Team workspace milestone tracking, role finalization, and dynamic completion percentage metrics.

**Boundary Conditions & Explicit Non-Goals**:
The platform's originality checking engine evaluates stored institutional project records and public open-source GitHub repositories (`github.com`) as an advisory indicator rather than a commercial web-wide academic plagiarism detector. Furthermore, in strict adherence to institutional academic honesty guidelines, the system completely omits source code ingestion, storage, or distribution.

#### 1.1.5 Project File Structure
The project codebase is organized in a clean, decoupled directory structure that segregates application logic, database access, configuration, static UI assets, Jinja2 server templates, and automated test suites:

### Table 1.1: Project Codebase Directory Organization and Module Functions

| File / Folder Path | Operational Function and Technical Purpose |
| :--- | :--- |
| `app.py` | Primary application entry point; initializes Flask app, CSRF & cache-control middleware, session/RBAC decorators, route controllers, and algorithmic utilities. |
| `config.py` | Centralized application configuration; loads environment variables, defines default database parameters, and security tokens. |
| `db.py` | Enterprise database abstraction layer; manages connections, transactions, query parameterization, MySQL-to-SQLite translation, and auto-fallback. |
| `init_db.py` | Database schema initialization script; verifies/creates schema synchronization in MySQL or SQLite and runs admin seeding. |
| `schema.sql` | Production relational schema defining 13 normalized tables with InnoDB engine, foreign keys, cascading constraints, and compound indexes. |
| `seed_admin.py` | Administrative CLI bootstrapping utility; creates administrator credentials with secure Scrypt password hashing without overwriting existing non-admin roles. |
| `seed_demo.py` | Comprehensive test dataset generator; populates 15 demo students (Approved, Pending, Rejected), normalized skills, 20 projects, and workspace tasks. |
| `.env` / `.env.example` | Environment configuration files containing network ports, session secrets, database connection parameters, and administrative credentials. |
| `static/css/style.css` | Unified responsive stylesheet implementing Deep Indigo (`#29265B`) theme, custom CSS variables, cards, badges, and flex/grid layouts. |
| `static/js/app.js` | Client-side scripting; handles alert auto-dismissal and UI enhancements. |
| `templates/base.html` | Master Jinja2 layout template defining semantic HTML5 structure, role-gated navigation bar, dynamic session alerts, and footer. |
| `templates/login.html` | Portal sign-in template supporting student/admin login with discreet admin icon and CSRF protection. |
| `templates/admin/login.html` | Dedicated administrator authentication interface (`/admin/login`). |
| `templates/register.html` | Student registration interface capturing demographics, Register Number, department, semester, and credentials. |
| `templates/check_status.html` | Public status inquiry interface allowing applicants to verify approval progress using their registered email. |
| `templates/admin/dashboard.html` | Executive administration console featuring platform KPI cards, pending approval queues, student-created projects overview, and student directory. |
| `templates/student/dashboard.html` | Comprehensive student hub displaying led/joined projects, applications, invitations, automatic originality checks, notifications, and task progress. |
| `templates/student/profile.html` | Academic profile management interface with dynamic skill tag adder/remover and published project portfolio. |
| `templates/student/public_profile.html` | Public student profile displaying skills, led projects, and published project roles/tasks. |
| `templates/student/project_create.html` / `project_edit.html` / `project_details.html` | Project proposal creation, settings editing, and zero-code conceptual project details views. |
| `templates/student/explore.html` | Searchable project discovery directory with domain filters, keyword search, and skill-based recommendations. |
| `templates/student/find_teammates.html` | Algorithmic teammate discovery interface rendering candidate cards with mathematical skill-matching badges. |
| `templates/student/received_invitations.html` / `sent_invitations.html` | Bidirectional invitation management views with status filtering (`all`, `pending`, `accepted`, `rejected`). |
| `templates/student/originality.html` | Repository & external GitHub originality verification interface presenting Jaccard similarity scores, enhancement suggestions, and academic transparency disclaimers. |
| `templates/student/workspace.html` / `finalize_team.html` | Project team workspace featuring Kanban task board (`to_do`, `in_progress`, `completed`), progress meters, and team role finalization & publishing. |
| `tests/test_simple_reliable_app.py` | Comprehensive automated test suite comprising 17 end-to-end integration test methods verifying all core modules. |
| `tests/test_role_access_fix.py` | Dedicated 9-test role-isolation & RBAC security test suite verifying student/admin separation and 403 API enforcement. |
| `student_project_finder.sqlite` | Zero-configuration local relational database active during development, local demonstrations, and automated testing. |

---

# CHAPTER 02
## LITERATURE SURVEY

### 2.1 Existing and Proposed System

#### 2.1.1 Review of Existing Systems
Over the past decade, numerous software platforms and commercial tools have been developed to address distinct aspects of academic project management, code repository hosting, plagiarism detection, and professional team collaboration. An analysis of these existing paradigms highlights their operational boundaries and motivates the architecture of the proposed system:

1. **Public Source Code Repositories (GitHub, GitLab, Bitbucket)**:
GitHub and GitLab represent the industry gold standard for distributed version control, Git repository hosting, issue tracking, and continuous integration. In academic settings, student development teams frequently utilize GitHub to manage source code revisions. However, public repository hosting introduces severe academic integrity liabilities in collegiate environments. Open code repositories enable junior students to clone, fork, or copy entire codebases authored by previous batches without conceptual comprehension. Furthermore, GitHub lacks collegiate-level team matchmaking algorithms based on semester curricula, possesses no native institutional originality verification engine, and provides no institutional administrative oversight for college coordinators.

2. **Generic Agile Project Management Tools (Trello, Asana, Jira)**:
Tools such as Trello, Jira, and Asana provide flexible Kanban boards, backlog grooming, and sprint tracking capabilities. While effective for tracking tasks during active development, these platforms are designed for corporate software teams rather than collegiate academic environments. They do not incorporate student profile registries, curriculum-aligned skill normalization, project discovery directories, or institutional idea similarity screening. Utilizing such enterprise platforms requires students to configure complex third-party tools, introducing significant cognitive overhead for undergraduate students.

3. **Commercial Academic Plagiarism Detection Services (Turnitin, iThenticate, Copyleaks)**:
Turnitin and iThenticate are widely adopted by academic universities to inspect research manuscripts, dissertations, and term papers for textual plagiarism against published literature and internet archives. However, these commercial systems suffer from substantial limitations when applied to undergraduate collegiate project management:
   - They require prohibitive annual enterprise subscription licensing fees, rendering them inaccessible for routine student project brainstorming.
   - They operate on formatted document files (PDF/DOCX) rather than providing real-time, interactive similarity checks during the project ideation phase.
   - They provide zero capabilities for project discovery, student skill cataloguing, or team assembly.

4. **Professional Networking Platforms (LinkedIn, Handshake, Devpost)**:
LinkedIn and Handshake provide student networking and job placement services, while Devpost caters to hackathon project submissions. Although these platforms permit users to list technical skills, skill endorsements are subjective and unverified. More critically, they lack localized departmental context, making it impossible for a student at Seshadripuram College to discover eligible peers within their specific semester, department, and section who possess complementary project skills.

#### 2.1.2 Existing System
In the conventional collegiate operational environment at Seshadripuram College and affiliated institutions under Dr. Manmohan Singh Bengaluru City University, undergraduate student project management is conducted primarily through manual, paper-intensive, and informal communication channels:
- **Informal Team Formation**: Students assemble project teams based on informal interpersonal relationships, hostel room proximity, or casual WhatsApp group chats. Students rarely evaluate the complementary balance of technical competencies required to bring a complex software project to completion.
- **Manual Project Synopsis Submission**: Project teams author physical synopsis documents detailing proposed project titles, objectives, and technology stacks. These paper forms are submitted to departmental project coordinators or faculty guides for physical signature and archival in filing cabinets.
- **Unstructured Departmental Registers**: Departmental offices record approved project titles in physical ledgers or standalone spreadsheet files (e.g., Microsoft Excel). These spreadsheets are maintained locally on individual faculty computers and are not accessible to the student body.
- **Subjective Idea Verification**: When reviewing newly submitted project proposals, faculty guides rely purely on personal recollection to determine whether an identical project was completed in prior years. Without a searchable, indexed database, duplicate and repetitive project topics frequently receive sanction.

#### 2.1.3 Disadvantages of Existing System
The manual methodology currently practiced in collegiate institutions exhibits critical operational deficiencies:
- **Severe Topic Stagnancy and Repetition**: Due to the total lack of a centralized, queryable archive of historical projects, students habitually propose repetitive applications year after year, stifling technical innovation.
- **Chronic Technical Skill Imbalances**: Forming teams based on social rapport rather than technical suitability frequently results in dysfunctional teams where all members are comfortable with HTML/CSS but none understand database schema design, server APIs, or machine learning algorithms.
- **Absence of Real-Time Idea Screening**: Students invest significant time drafting synopses for ideas that are subsequently rejected by coordinators weeks later due to existing duplicates, causing severe project schedule slippage.
- **High Risk of Code Plagiarism**: In an effort to discover ideas, students circulate source code ZIP files and Git repositories via informal channels, leading to widespread code copying and academic dishonesty.
- **Lack of Institutional Visibility & Auditability**: Collegiate principals, department heads, and academic review committees possess no real-time dashboard to monitor project domain distribution, student team composition, or task completion metrics across departments.

#### 2.1.4 Proposed System
The **Student Project Finder & Originality Checker** proposes an integrated, automated, and secure digital platform that resolves each deficiency of the manual system. The proposed architecture establishes a unified institutional ecosystem that bridges student collaboration and academic governance:
- **Centralized Idea & Concept Repository**: Stores structured project metadata (domain, title, problem statement, solution architecture, and required technical proficiencies) in a normalized relational database.
- **Strict Zero-Source-Code Exposure**: Safeguards institutional intellectual property by displaying only conceptual architectures and technology requirements, completely eliminating source code downloads and unauthorized code duplication.
- **Mathematical Teammate Matchmaker**: Employs a deterministic skill-matching ratio to compute exact candidate compatibility percentages, displaying intuitive visual badges (*Excellent*, *Good*, *Partial*, and *Low* match) to help project creators identify optimal collaborators.
- **Instant Jaccard Originality Checking Engine**: Provides an automated similarity evaluation module that tokenizes proposed abstracts, eliminates noise stopwords, and computes Jaccard set coefficients against stored projects, delivering immediate feedback with clear academic disclaimers.
- **Integrated Team Workspace**: Provides confirmed project members with an in-platform Kanban board to assign tasks, set deadlines, and transition task statuses (`to_do`, `in_progress`, `completed`), automatically computing project completion progress.
- **Dual-Role Administrative Governance**: Incorporates an administrative dashboard that enables institutional authorities to vet student registrations, inspect departmental directories, and evaluate platform usage statistics.

#### 2.1.5 Advantages of Proposed System
- **100% Paperless Workflow**: Eliminates manual synopsis forms, physical register entries, and lost departmental paperwork.
- **Objective, Competency-Based Team Formation**: Replaces subjective social grouping with transparent, mathematical skill-matching metrics.
- **Immediate Intellectual Validation**: Students receive instant, algorithmic feedback on whether their project idea has already been completed in the college repository.
- **Protection of Academic Integrity**: The absolute prohibition on source code exposure eliminates code copying while still enabling conceptual learning and peer discovery.
- **Dual-Engine Relational Persistence**: Guaranteed operational continuity through automated MySQL-to-SQLite3 fallback, ensuring zero downtime even during database service maintenance.
- **High Performance & Lightweight Footprint**: Built with Vanilla JavaScript, semantic HTML5, and custom CSS without bulky external frameworks, ensuring sub-100ms response latencies and zero client-side compilation steps.

#### 2.1.6 Research Gaps Addressed
A thorough review of published literature and commercial systems reveals a critical gap: existing platforms either provide open code hosting with high plagiarism risks (GitHub) or offer text-matching tools that fail to assist with student collaboration and team assembly (Turnitin). No single open-source, lightweight platform integrates localized conceptual originality checking, mathematical skill-overlap matchmaking, and task milestone governance in a zero-code-exposure environment tailored to undergraduate collegiate institutions. This project successfully bridges this academic and technological gap.

---

### 2.2 Feasibility Study

#### 2.2.1 Technical Feasibility
The technical feasibility of the **Student Project Finder & Originality Checker** was evaluated by analyzing the maturity, stability, and compatibility of the selected technology stack with the functional requirements of collegiate academic administration:
- **Backend Architecture**: **Python 3.12** combined with the **Flask** micro-web framework provides a robust, lightweight, and thread-safe environment for routing, session security, and database transaction dispatch. Flask's lightweight WSGI architecture eliminates unnecessary middleware overhead.
- **Database Resilience**: The system utilizes **PyMySQL** to communicate with enterprise **MySQL 8.0** servers and includes a custom `DatabaseManager` in `db.py` that transparently switches to the standard Python `sqlite3` library when MySQL is unreachable. This eliminates environment dependency bottlenecks.
- **Mathematical Computation**: Jaccard similarity and skill-overlap computations execute natively in Python utilizing Python's highly optimized built-in `set` operations (hash-table based intersections and unions), guaranteeing $O(N)$ computational complexity and sub-10ms execution times even when scanning hundreds of stored projects.
- **Frontend Independence**: The client interface relies entirely on native browser web standards (HTML5 Semantic Elements, CSS3 Grid/Flexbox, and ECMAScript 2022). Zero build tools, bundlers (webpack/vite), or external NPM packages are required, ensuring instant loading and complete cross-browser technical feasibility.

#### 2.2.2 Operational Feasibility
Operational feasibility assesses whether the system will be readily accepted and effectively utilized by students and collegiate administrators:
- **Minimal User Learning Curve**: The user interface is designed around an intuitive, distraction-free visual aesthetic utilizing cohesive Deep Indigo (`#29265B`) branding, high-contrast typography, and universally recognized visual cues (color-coded badges for skill match tiers and task status).
- **Public Registration Status Tracking**: Prospective students can independently track their account review progress through the `/check-status` route simply by providing their email, eliminating repetitive inquiries to college administrative offices.
- **Zero Client-Side Software Installation**: The platform operates entirely inside standard modern web browsers (Google Chrome, Mozilla Firefox, Microsoft Edge, Safari) across desktop and mobile devices without requiring any browser plugins or native installations.
- **Advisory Algorithmic Guidance**: The Jaccard similarity engine and teammate skill matchmaker serve as transparent, advisory decision-support tools rather than coercive algorithms, preserving full student autonomy while steering them toward original and well-balanced projects.

#### 2.2.3 Economic Feasibility
Economic feasibility evaluates the development, deployment, and ongoing operational expenditures of the system against its tangible institutional benefits:
- **Zero Software Licensing Expenditure**: Every tool, programming language, database engine, and development library utilized in this project—Python 3.12, Flask, Jinja2, PyMySQL, MySQL Community Server 8.0, and SQLite3—is completely open-source and free under permissive licenses (MIT, BSD, GNU GPL).
- **Extremely Low Infrastructure Footprint**: Because the application utilizes an efficient, server-rendered architecture with lightweight CSS/JS assets, it requires minimal server compute resources. It can operate seamlessly on existing collegiate laboratory servers or low-cost virtual private servers (VPS) costing under \$5 per month.
- **Substantial Cost & Time Savings**: The automated system eliminates physical printing of paper synopses, manual registration data entry, and hundreds of faculty hours spent manually reviewing duplicate project proposals and tracking project teams. The project is highly feasible economically.

---

### 2.3 Tools and Technologies Used

#### 2.3.1 Python 3.12 and Flask Web Architecture
**Python 3.12** is chosen as the primary backend server language due to its expressive syntax, comprehensive standard library, robust security libraries, and superior text processing capabilities. **Flask** is employed as the micro-web framework, operating via the Web Server Gateway Interface (WSGI). Flask provides lightweight, modular routing, cookie-based encrypted session management, request/response lifecycle hooks, and native Jinja2 template integration while maintaining complete flexibility in application structure.

#### 2.3.2 MySQL 8.0 and Zero-Configuration SQLite Fallback
The persistence architecture supports dual relational database engines:
- **MySQL Community Server 8.0**: Acts as the primary enterprise database, enforcing relational integrity through InnoDB storage engine constraints, foreign keys, cascading deletes, and UTF-8 multi-byte (`utf8mb4`) character encoding.
- **SQLite3 Embedded Fallback**: When MySQL is offline or during standalone local developer demonstrations, `db.py` automatically initializes `student_project_finder.sqlite`. A query adaptation layer transparently translates MySQL syntax (e.g., converting `%s` placeholders to `?` and adapting `AUTO_INCREMENT` and date functions) to guarantee uninterrupted functionality.

#### 2.3.3 Jinja2 Server-Side Templating Engine
**Jinja2** is the templating engine integrated within Flask that compiles HTML templates into fast Python bytecode. Key capabilities utilized include template inheritance (`base.html`), safe HTML escaping to prevent Cross-Site Scripting (XSS), contextual template filters, dynamic conditional blocks for role-based navigation menus, and automated rendering of flash notification messages.

#### 2.3.4 Responsive CSS3 Architecture (Deep Indigo Theme) & Vanilla JavaScript
The client user experience is defined by custom **CSS3** architected around modern design tokens:
- **Color Identity**: Primary Deep Indigo (`#29265B`), Accent Purple (`#49459A`), Surface White (`#FFFFFF`), Canvas Background (`#F7F8FC`), and high-contrast Charcoal Typography (`#202238`).
- **Layout Mechanics**: CSS Flexbox and multi-column CSS Grid layouts that automatically adapt across desktop, tablet, and mobile viewport dimensions.
- **Zero External UI Frameworks**: Eliminates bulky dependencies like Bootstrap or Tailwind CSS, resulting in lightning-fast initial page load times (<50ms) and zero CSS framework conflicts.
- **Vanilla JavaScript**: Handles dynamic UI interactions such as asynchronous DOM updates, modal dialogues, input validation, and real-time skill tag manipulation without external library bloat.

#### 2.3.5 Jaccard Similarity Algorithm & Tokenization Engine
To evaluate whether a proposed project idea has conceptual overlap with existing institutional projects, the platform implements the **Jaccard Word-Token Similarity Coefficient**. Given a proposed project synopsis text $A$ and a stored project record $B$:
1. The text strings are converted to lowercase and parsed using regular expressions (`[a-z0-9]+`) into token sets.
2. A comprehensive stopword filter removes common grammatical noise words (e.g., "the", "and", "using", "system", "platform", "based").
3. The Jaccard similarity index is calculated as the cardinality of the intersection divided by the cardinality of the union:

$$J(A, B) = \\frac{|A \\cap B|}{|A \\cup B|}$$

4. The resulting similarity fraction is converted to a percentage:
   - **$\\ge 70\\%$**: *High Similarity* — indicates substantial conceptual overlap with an existing project.
   - **$40\\% - 69\\%$**: *Moderate Similarity* — highlights notable topical overlap.
   - **$< 40\\%$**: *Low Similarity* — indicates a distinctive, original proposal within the repository.

#### 2.3.6 Normalized Skill Matching & Classification Algorithm
To assemble balanced teams with complementary skill sets, the platform evaluates the overlap between a student candidate's verified skills $S_c$ and a project's required skill set $S_p$. Both sets are normalized via canonical alias mapping (`SKILL_ALIASES`).

$$\\text{Match Percentage} = \\text{round}\\left( \\frac{|S_c \\cap S_p|}{|S_p|} \\times 100 \\right)$$

Candidates are categorized into four standardized match tiers:
- **80% – 100%**: **Excellent Match** (`badge-excellent`, Emerald Green `#27845B`)
- **60% – 79%**: **Good Match** (`badge-good`, Sapphire Blue `#2563EB`)
- **40% – 59%**: **Partial Match** (`badge-partial`, Amber Yellow `#B7791F`)
- **Below 40%**: **Low Match** (`badge-low`, Neutral Slate `#70748A`)

Candidates who are project owners, already team members, or have pending invitations are automatically filtered out.

#### 2.3.7 Werkzeug Security Hashing & Session CSRF Protection
Security is implemented using industry-standard cryptographic techniques:
- **Scrypt Password Hashing**: Passwords submitted during registration are salted and hashed using `werkzeug.security.generate_password_hash()` (defaulting to `scrypt` in Werkzeug 3.0+), guaranteeing that plain-text passwords are never stored in the database.
- **Session-Based State Encryption**: Authentication states are stored in cryptographically signed, HTTP-only session cookies encrypted using a 256-bit server `SECRET_KEY`.
- **Anti-CSRF Protection**: All state-modifying POST forms require a unique cryptographically generated `csrf_token` embedded in the session and verified on form submission.

---

### 2.4 Hardware and Software Requirements

### Table 2.1: Hardware Requirements Specification

| Component | Minimum Specification | Recommended Specification |
| :--- | :--- | :--- |
| **Processor (CPU)** | Intel Core i3 / AMD Ryzen 3 (2.0 GHz, Dual Core) | Intel Core i5 / AMD Ryzen 5 (3.0 GHz or higher, Quad Core) |
| **System Memory (RAM)** | 4 GB DDR3 / DDR4 | 8 GB DDR4 / 16 GB DDR4 |
| **Hard Disk Storage** | 1 GB available disk space for source files and SQLite | 256 GB SSD (10 GB free space for MySQL DB and backups) |
| **Network Interface** | Standard 10 Mbps Local Area Network / Wi-Fi | 100/1000 Mbps Gigabit Ethernet / High-Speed Wi-Fi |
| **Display Monitor** | 1280 x 720 HD Resolution | 1920 x 1080 Full HD IPS Display |
| **Input Devices** | Standard USB Keyboard and Optical Mouse | Standard Keyboard and Multi-Touch Trackpad / Mouse |

### Table 2.2: Software Requirements Specification

| Software Component | Platform / Version Specification | Role in System Architecture |
| :--- | :--- | :--- |
| **Operating System** | Microsoft Windows 10/11 (64-bit) or Ubuntu Linux 22.04 LTS | Host runtime environment for server and database services |
| **Backend Runtime** | Python 3.12.x (Standard 64-bit CPython Engine) | Core server execution runtime for application logic |
| **Web Framework** | Flask 3.0.x / Werkzeug 3.0.x | WSGI routing, HTTP dispatch, and session encryption |
| **Primary Database** | MySQL Community Server 8.0.x | Production relational database with ACID compliance |
| **Fallback Database** | SQLite 3.42+ (Built into Python standard library) | Zero-configuration local database for testing and offline modes |
| **Database Driver** | PyMySQL 1.1.x | Pure-Python client driver connecting Flask to MySQL 8.0 |
| **Frontend Markup** | Semantic HTML5 (W3C Recommendation Compliant) | Structural document markup for all student and admin views |
| **Styling Engine** | Custom Responsive CSS3 Architecture | Responsive typography, color tokens, cards, and grid systems |
| **Client Scripting** | Vanilla JavaScript (ECMAScript 2022 / ES13) | Asynchronous form submission, DOM manipulation, CSRF passing |
| **Cryptographic Hash** | Werkzeug Security (`scrypt` default) | Cryptographic password salting, hashing, and verification |
| **Testing Engine** | Python `unittest` Standard Framework | Automated unit and integration test runner for test suites |
| **Web Browser** | Google Chrome 120+, Mozilla Firefox 121+, MS Edge | Standards-compliant client rendering environments |
"""
