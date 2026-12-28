# section_front_matter.py

FRONT_MATTER_MD = r"""STUDENT PROJECT FINDER & ORIGINALITY CHECKER: WEB-BASED ACADEMIC COLLABORATION AND PROJECT ORIGINALITY CHECKING PLATFORM

A project report submitted in partial fulfillment of the requirements for the award of degree of
BACHELOR OF COMPUTER APPLICATIONS
of
Dr. Manmohan Singh Bengaluru City University

[UNIVERSITY_LOGO]

By 
POOJA R
U18GH24S0163

Under the Guidance of 
Mrs. TEJASVINI K

[COLLEGE_LOGO]

SESHADRIPURAM COLLEGE
# 27, Nagappa Street, Seshadripuram, Bengaluru-560 020
Permanently Affiliated to Dr. Manmohan Singh Bengaluru City University
Recognised Under Section 2(f) and 12(B) of the University Grants Commission Act, 1956
ISO 9001:2015 Certified | AICTE Approved | NAAC Grade: A++
Website: www.spmcollege.ac.in  www.pg.spmcollege.ac.in
2026 - 27

---

STUDENT PROJECT FINDER & ORIGINALITY CHECKER: WEB-BASED ACADEMIC COLLABORATION AND PROJECT ORIGINALITY CHECKING PLATFORM

A project report submitted in partial fulfillment of the requirements for the award of degree of
BACHELOR OF COMPUTER APPLICATIONS
of
Dr. Manmohan Singh Bengaluru City University

[UNIVERSITY_LOGO]

By 
POOJA R
U18GH24S0163

Under the Guidance of
Mrs. TEJASVINI K

[COLLEGE_LOGO]

SESHADRIPURAM COLLEGE
# 27, Nagappa Street, Seshadripuram, Bengaluru-560 020
Permanently Affiliated to Dr. Manmohan Singh Bengaluru City University
Recognised Under Section 2(f) and 12(B) of the University Grants Commission Act, 1956
ISO 9001:2015 Certified | AICTE Approved | NAAC Grade: A++
Website: www.spmcollege.ac.in  www.pg.spmcollege.ac.in
2026 - 27

---

[COLLEGE_LOGO]

SESHADRIPURAM COLLEGE
# 27, Nagappa Street, Seshadripuram, Bengaluru-560 020
Permanently Affiliated to Dr. Manmohan Singh Bengaluru City University
Recognised Under Section 2(f) and 12(B) of the University Grants Commission Act, 1956
ISO 9001:2015 Certified | AICTE Approved | NAAC Grade: A++
Website: www.spmcollege.ac.in  www.pg.spmcollege.ac.in

## CERTIFICATE

This is to Certify that **POOJA R** bearing **U18GH24S0163** has completed her Fifth semester project work entitled **"STUDENT PROJECT FINDER & ORIGINALITY CHECKER: WEB-BASED ACADEMIC COLLABORATION AND PROJECT ORIGINALITY CHECKING PLATFORM"** as a partial fulfillment for the award of Bachelor of Computer Applications degree, during the academic year 2026 - 27 under my supervision.

<br><br>

| Signature of Internal Guide | Signature of HOD |
| :--- | :--- |
| **Mrs. Tejasvini K** | **Prof. Rajeswari V** |

<br><br>

**External Examiner:** .................................................... &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; **Internal Examiner:** ....................................................

---

## DECLARATION

I, **POOJA R**, student of Fifth semester BCA, Seshadripuram College, bearing USN **U18GH24S0163** hereby declare that the project entitled **"STUDENT PROJECT FINDER & ORIGINALITY CHECKER: WEB-BASED ACADEMIC COLLABORATION AND PROJECT ORIGINALITY CHECKING PLATFORM"** has been carried out by me under the supervision of Internal Guide **Mrs. TEJASVINI K**, Assistant Professor and submitted in partial fulfillment of the requirements for the award of the Degree of Bachelor of Computer Applications by the Dr. Manmohan Singh Bengaluru City University during the academic year 2026-27. This report has not been submitted to any other Organization/University for any award of degree or certificate.

<br><br>

**Name:** POOJA R  
**Signature:**

---

## ACKNOWLEDGEMENT

I take this opportunity to first express my heartfelt gratitude to God for providing me with the strength, wisdom, and perseverance to successfully complete my project and this report.

I would also like to sincerely thank my parents for their constant support, encouragement, and belief in me throughout this journey. Their guidance and motivation have been a strong foundation for my achievements.

First and foremost, I am extremely thankful to **Maj Dr. Anandappa I**, Principal, Seshadripuram College, for providing me with the platform and encouragement to take up this project as part of my academic curriculum.

I extend my heartfelt thanks to **Prof. Rajeswari V**, Head of the Department of Computer Science, for her constant support, motivation, and for facilitating a smooth academic environment.

I would also like to express my deep appreciation to my project guide **Mrs. TEJASVINI K**, Assistant Professor, for her invaluable guidance, continuous feedback, and encouragement throughout the course of the project. Her insights and support played a crucial role in successfully completing this experience.

Lastly, I thank all faculty members of the Department of Computer Science and my peers for their cooperation, suggestions, and encouragement.

<br><br>

**POOJA R**  
**U18GH24S0163**

---

## ABSTRACT

The **Student Project Finder & Originality Checker** is a secure, full-stack web-based platform designed to streamline student project discovery, automate conceptual originality verification, and assemble balanced project teams for Seshadripuram College and institutions affiliated with Dr. Manmohan Singh Bengaluru City University. The platform directly replaces fragmented departmental spreadsheets, informal social messaging coordination, and unverified project synopses with a centralized, verified digital repository.

The system is implemented using **Python 3.12** and the **Flask** web framework, backed by a resilient dual-persistence engine utilizing **MySQL Community Server 8.0** with an automated, zero-configuration **SQLite3** local storage fallback (`student_project_finder.sqlite`). The core application provides five functional modules: a Canonical Skill Profile Builder capturing student competencies into a normalized relational matrix; a Dual-Role Authentication Gateway; an Algorithmic Teammate Matchmaker ranking candidates via mathematical skill overlap $\text{round}\left(\frac{\text{Matched}}{\text{Required}} \times 100\right)$; a Repository & External Originality Checker computing Jaccard Word-Token Similarity $J(A, B) = \frac{|A \cap B|}{|A \cup B|}$ on non-stopword tokens against both institutional college projects and public GitHub repositories with prominent academic integrity disclaimers; and a Lightweight Team Kanban Workspace tracking milestone task progression (`to_do`, `in_progress`, `completed`) with team finalization and portfolio publishing.

To safeguard academic integrity, the platform strictly enforces a **Zero-Source-Code Exposure Policy** (no code uploads, no code viewing, and no code downloads), allowing students to discover conceptual architectures, problem statements, and technology stacks without enabling code plagiarism. Submissions and team invitations are governed with atomic transactional safety.

The frontend is developed using responsive semantic **HTML5**, custom responsive **CSS3** utilizing a Deep Indigo (`#29265B`) design architecture, and **Vanilla JavaScript**, communicating with the backend via secure HTTP requests with CSRF protection. Comprehensive automated testing across **26 unit and integration test suites** (17 functional module suites and 9 role-isolation suites) validated 100% operational reliability across all modules, achieving zero ID collisions, zero code leaks, and 100% test pass rate.

---

## TABLE OF CONTENTS

| No. | Title | Page |
| :--- | :--- | :--- |
| **1.** | **INTRODUCTION**<br>1.1 Project Description<br>1.1.1 Background<br>1.1.2 Project Overview<br>1.1.3 Objectives<br>1.1.4 Scope of the Project<br>1.1.5 Project File Structure | **01 - 06** |
| **2.** | **LITERATURE SURVEY**<br>2.1 Existing and Proposed System<br>2.2 Feasibility Study<br>2.3 Tools and Technologies Used<br>2.4 Hardware and Software Requirements | **07 - 16** |
| **3.** | **SOFTWARE REQUIREMENTS SPECIFICATION**<br>3.1 Users<br>3.2 Use Case Diagram<br>3.3 Functional Requirements<br>3.4 Non-Functional Requirements | **17 - 24** |
| **4.** | **SYSTEM DESIGN**<br>4.1 System Perspective<br>4.2 Context Diagram & High-Level System Architecture | **25 - 28** |
| **5.** | **DETAILED DESIGN**<br>5.1 Sequence Diagrams<br>5.2 Collaboration Diagrams<br>5.3 Activity Diagram<br>5.4 Database Design | **29 - 38** |
| **6.** | **IMPLEMENTATION**<br>6.1 Coding<br>6.2 System Walkthrough | **39 - 54** |
| **7.** | **SOFTWARE TESTING**<br>7.1 Testing Strategy<br>7.2 Unit Testing<br>7.3 Integration Testing<br>7.4 Test Cases<br>7.5 Test Execution Summary<br>7.6 Test Results Analysis | **55 - 64** |
| **8.** | **CONCLUSION** | **65** |
| **9.** | **FUTURE ENHANCEMENTS** | **66** |
| &nbsp; | **APPENDIX A: BIBLIOGRAPHY AND REFERENCES** | **67 - 68** |
| &nbsp; | **APPENDIX B: USER MANUAL** | **69 - 72** |
| &nbsp; | **APPENDIX C: TEST EXECUTION SCRIPTS AND TERMINAL OUTPUT** | **73 - 84** |

---

## List of Figures

| S. No. | Figure No. | Title | Page No. |
| :--- | :--- | :--- | :--- |
| 1 | Figure 3.1 | Use Case Diagram — Student Project Finder & Originality Checker | 19 |
| 2 | Figure 4.1 | Context Diagram — System Boundaries and External Actor Data Flows | 26 |
| 3 | Figure 4.2 | High-Level Three-Tier Architecture & Persistence Fallback Engine | 27 |
| 4 | Figure 5.1 | Sequence Diagram — Student Registration & Admin Approval Workflow | 30 |
| 5 | Figure 5.2 | Sequence Diagram — Jaccard Originality Checking & Similarity Matching Flow | 32 |
| 6 | Figure 5.3 | Collaboration Diagram — Teammate Skill Matching & Invitation Flow | 34 |
| 7 | Figure 5.4 | Activity Diagram — End-to-End Project Creation, Team Finalization & Task Tracking | 36 |
| 8 | Figure 5.5 | Entity-Relationship (ER) Diagram — Normalized Relational Database Schema | 37 |
| 9 | Figure 6.1 | Main Portal — Homepage, Hero Banner & Quick Access Gateway | 48 |
| 10 | Figure 6.2 | Dual-Role Authentication Gateway (Student & Admin Login) | 49 |
| 11 | Figure 6.3 | Student Registration & Real-Time `/check-status` Governance Screen | 50 |
| 12 | Figure 6.4 | Student Academic Profile & Normalized Skill Matrix Builder | 50 |
| 13 | Figure 6.5 | Project Proposal Creation & Required Skills Definition Interface | 51 |
| 14 | Figure 6.6 | Explore Projects Directory — Domain Filters & Zero-Code Discovery | 51 |
| 15 | Figure 6.7 | Find Teammates Engine — Ranked Candidate Cards & Skill Match Badges | 52 |
| 16 | Figure 6.8a | Project Originality Checker — Jaccard Similarity Report & Academic Disclaimer | 53 |
| 17 | Figure 6.8b | Team Workspace & Kanban Task Management Dashboard | 54 |

---

## List of Tables

| S. No. | Table No. | Title | Page No. |
| :--- | :--- | :--- | :--- |
| 1 | Table 1.1 | Project Codebase Directory Organization and Module Functions | 05 |
| 2 | Table 2.1 | Hardware Requirements Specification | 15 |
| 3 | Table 2.2 | Software Requirements Specification | 16 |
| 4 | Table 3.1 | User Summary — Categories, Privileges, and Functional Interfaces | 18 |
| 5 | Table 5.1 | Database Schema — Complete Data Dictionary Across 8 Core Tables (of 13 Schema Tables) | 38 |
| 6 | Table 7.1 | Group 1 — Student Registration & Admin Approval Test Cases | 56 |
| 7 | Table 7.2 | Group 2 — Profile Management & Individual Skills Test Cases | 57 |
| 8 | Table 7.3 | Group 3 — Project Creation, Explore & Zero-Code Discovery Test Cases | 58 |
| 9 | Table 7.4 | Group 4 — Teammate Skill Matching & Invitation Workflow Test Cases | 59 |
| 10 | Table 7.5 | Group 5 — Jaccard Originality Checker & Academic Disclaimer Test Cases | 60 |
| 11 | Table 7.6 | Group 6 — Team Workspace, Kanban Tasks & System Security Test Cases | 61 |
| 12 | Table 7.7 | Automated Test Execution Summary Across All Functional Modules | 62 |
| 13 | Table B.1 | Common Operational Issues, Root Causes, and Troubleshooting Steps | 72 |
| 14 | Table C.1 | Automated Test Execution Environment Parameters | 73 |
| 15 | Table C.2 | Final Test Execution Suite Results and Verifiable Outcome Matrix | 84 |
"""
