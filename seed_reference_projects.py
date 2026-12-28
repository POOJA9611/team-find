"""
Repeatable, transaction-safe seeder for 30 Historical Senior Project Reference Records.

Design guarantees:
- NEVER runs automatically on application startup.
- Uses the existing db.py connectivity layer (works identically on MySQL 8.0 and SQLite).
- Inserts into existing `projects` and `project_required_skills` tables (zero schema changes).
- Assigns ownership to the existing approved `admin` account with `status='closed'` so:
    * Zero fake senior student identities or register numbers are invented.
    * Ordinary students cannot edit or delete reference records.
    * Records are excluded from `/explore` team recruitment.
    * Records are fully included in Originality Checker comparisons via LEFT JOIN.
- Strictly idempotent: checks existing titles (case-insensitive) and skills before inserting.
- Never overwrites or deletes any existing genuine project records.

Usage:
    python seed_reference_projects.py
"""
import sys
from db import db

HISTORICAL_REFERENCE_PROJECTS = [
    {
        "title": "Smart Library Book Recommendation and Issue Tracker",
        "domain": "Web Development",
        "description": (
            "[Historical Reference] Automated college library portal that tracks book availability, "
            "student borrowing history, overdue fines, and personalized book recommendations. "
            "Objectives: Eliminate manual ledger tracking, reduce late returns, and help students discover relevant textbooks. "
            "Main Features: Barcode/ID book lookup, due-date reminders, fine calculation, reservation queue, and reading-trend recommendations. "
            "Keywords: library management, book issue, return tracking, overdue fine, recommendation, catalog search."
        ),
        "technologies": ["Python", "Flask", "MySQL", "HTML", "CSS", "JavaScript"],
    },
    {
        "title": "Automated Timetable Generator Using Genetic Algorithm",
        "domain": "Artificial Intelligence",
        "description": (
            "[Historical Reference] Intelligent academic scheduling engine that automatically creates clash-free "
            "college timetables balancing faculty availability, lab capacities, and subject hours. "
            "Objectives: Remove manual scheduling conflicts and optimize room and staff utilization. "
            "Main Features: Constraint-based genetic optimization, faculty load balancing, lab slot allocation, and printable PDF export. "
            "Keywords: timetable scheduling, genetic algorithm, clash-free, faculty availability, constraint satisfaction, room allocation."
        ),
        "technologies": ["Python", "Flask", "MySQL", "HTML", "CSS", "JavaScript"],
    },
    {
        "title": "Digital College Notice Board and Emergency Broadcast Portal",
        "domain": "Collaboration and Web Development",
        "description": (
            "[Historical Reference] Centralized digital announcement platform replacing paper notice boards "
            "with department-targeted circulars, event alerts, and urgent broadcast messages. "
            "Objectives: Deliver timely official updates to students and staff with verifiable archive history. "
            "Main Features: Role-based posting, department/semester targeting, scheduled announcements, attachment support, and read tracking. "
            "Keywords: notice board, circular, campus announcement, broadcast alert, department feed, archive."
        ),
        "technologies": ["Python", "Flask", "MySQL", "HTML", "CSS", "UI Design"],
    },
    {
        "title": "Student Grievance Redressal and Ticket Tracking System",
        "domain": "Web Development",
        "description": (
            "[Historical Reference] Structured online complaint and grievance portal enabling students to submit "
            "academic or hostel issues with transparent status tracking and escalation timelines. "
            "Objectives: Improve accountability, privacy, and resolution speed for campus grievances. "
            "Main Features: Anonymous or identified submission, ticket numbering, category routing, SLA escalation, and resolution feedback. "
            "Keywords: grievance redressal, complaint ticket, escalation, anonymous reporting, resolution tracking, student support."
        ),
        "technologies": ["Python", "Flask", "MySQL", "Authentication", "HTML", "CSS"],
    },
    {
        "title": "College Bus Route Tracking and Pass Management Portal",
        "domain": "IoT",
        "description": (
            "[Historical Reference] Campus transport coordination web app managing student bus passes, "
            "route schedules, stop timings, and live GPS location updates from college buses. "
            "Objectives: Reduce waiting times and digitize annual bus-pass issuance and verification. "
            "Main Features: Route stop map, QR bus pass verification, delay alerts, seat capacity stats, and fee renewal status. "
            "Keywords: bus tracking, gps route, transport pass, qr pass, commute schedule, delay notification."
        ),
        "technologies": ["Python", "Flask", "MySQL", "JavaScript", "IoT", "REST API"],
    },
    {
        "title": "Hostel Room Allocation and Mess Fee Management System",
        "domain": "Web Development",
        "description": (
            "[Historical Reference] Integrated hostel administration portal for room allotment, visitor logs, "
            "maintenance complaints, and monthly mess billing records. "
            "Objectives: Automate hostel occupancy management and transparent mess fee calculation. "
            "Main Features: Room capacity matrix, roommate preference notes, mess attendance rebate, visitor logbook, and fee receipts. "
            "Keywords: hostel management, room allocation, mess bill, visitor log, maintenance request, occupancy."
        ),
        "technologies": ["Python", "Flask", "MySQL", "HTML", "CSS", "Database Design"],
    },
    {
        "title": "Online Exam Proctoring and Integrity Monitoring System",
        "domain": "Cyber Security",
        "description": (
            "[Historical Reference] Browser-assisted online examination tool that detects tab switching, "
            "multiple faces, and irregular activity logs to support fair remote assessments. "
            "Objectives: Strengthen integrity of internal online tests while keeping reviewer workflows simple. "
            "Main Features: Timed quiz delivery, tab-blur logging, periodic webcam frame alerts, anomaly summary report, and audit trail. "
            "Keywords: online exam, proctoring, tab switching, integrity monitor, assessment security, face detection."
        ),
        "technologies": ["Python", "Flask", "OpenCV", "JavaScript", "MySQL", "Authentication"],
    },
    {
        "title": "Alumni Network and Mentorship Connection Platform",
        "domain": "Collaboration and Web Development",
        "description": (
            "[Historical Reference] Institutional alumni portal connecting graduating students with alumni mentors "
            "for career guidance, mock interviews, internship referrals, and reunion updates. "
            "Objectives: Build a lasting mentorship ecosystem between alumni and current batches. "
            "Main Features: Batch directory, mentorship request workflow, job referral board, Q&A forum, and event RSVP tracking. "
            "Keywords: alumni network, mentorship, career guidance, referral board, graduate directory, reunion."
        ),
        "technologies": ["Python", "Flask", "MySQL", "HTML", "CSS", "UI Design"],
    },
    {
        "title": "Campus Canteen Pre-Ordering and Queue Reduction App",
        "domain": "Web Development",
        "description": (
            "[Historical Reference] Responsive web application allowing students to browse daily canteen menus, "
            "place timed pre-orders, and pick up meals using generated token numbers. "
            "Objectives: Cut peak break-time queues and reduce food preparation waste. "
            "Main Features: Live menu availability, time-slot ordering, pickup token display, daily sales dashboard, and inventory flags. "
            "Keywords: canteen order, pre-order, food token, queue reduction, menu management, pickup slot."
        ),
        "technologies": ["Python", "Flask", "MySQL", "HTML", "CSS", "JavaScript"],
    },
    {
        "title": "Academic Project Proposal Archive and Keyword Explorer",
        "domain": "Education Technology",
        "description": (
            "[Historical Reference] Searchable digital repository cataloging past undergraduate project abstracts, "
            "objectives, domains, and technology tags to assist new batches during topic selection. "
            "Objectives: Preserve institutional project knowledge and prevent accidental topic duplication. "
            "Main Features: Multi-filter search, domain tagging, keyword cloud, abstract previews, and exportable bibliography summaries. "
            "Keywords: project archive, abstract search, keyword explorer, capstone catalog, topic selection, repository."
        ),
        "technologies": ["Python", "Flask", "MySQL", "SQL", "HTML", "CSS"],
    },
    {
        "title": "Student Performance Prediction and Dropout Early-Warning Dashboard",
        "domain": "Data Analytics",
        "description": (
            "[Historical Reference] Predictive academic analytics dashboard combining attendance percentages, "
            "internal test trends, and assignment completion to flag at-risk students early. "
            "Objectives: Enable timely mentoring interventions before semester-end examinations. "
            "Main Features: Feature-based risk scoring, cohort comparison charts, CSV bulk upload, subject bottleneck view, and advisor alerts. "
            "Keywords: performance prediction, dropout warning, student analytics, risk scoring, attendance trend, intervention."
        ),
        "technologies": ["Python", "Pandas", "MySQL", "Data Analysis", "Visualization", "Flask"],
    },
    {
        "title": "Personal Expense Tracker and Budget Analytics Portal",
        "domain": "Finance",
        "description": (
            "[Historical Reference] Student-focused personal finance web app for recording daily expenses, "
            "categorizing spending, setting monthly budgets, and reviewing visual savings reports. "
            "Objectives: Encourage disciplined student budgeting with clear category-wise insights. "
            "Main Features: Expense logging, recurring bill reminders, monthly cap alerts, category pie charts, and CSV statement export. "
            "Keywords: expense tracker, personal budget, spending analytics, savings goal, financial summary, category chart."
        ),
        "technologies": ["Python", "Flask", "MySQL", "Pandas", "JavaScript", "Visualization"],
    },
    {
        "title": "Hospital Appointment Scheduling and Queue Token System",
        "domain": "Healthcare",
        "description": (
            "[Historical Reference] Outpatient clinic booking portal managing doctor schedules, patient slot reservations, "
            "digital queue tokens, and follow-up visit reminders. "
            "Objectives: Minimize crowded waiting rooms and streamline clinic reception workflows. "
            "Main Features: Doctor availability calendar, token estimation, cancellation rescheduling, patient history notes, and SMS/email alert stubs. "
            "Keywords: hospital appointment, doctor scheduling, queue token, outpatient clinic, slot booking, healthcare."
        ),
        "technologies": ["Python", "Flask", "MySQL", "HTML", "CSS", "REST API"],
    },
    {
        "title": "Phishing URL Detection and Website Safety Classifier",
        "domain": "Cyber Security",
        "description": (
            "[Historical Reference] Machine-learning web security tool analyzing URL lexical patterns, domain age signals, "
            "and suspicious redirect traits to classify potentially unsafe phishing websites. "
            "Objectives: Protect students and non-technical users from credential theft and malicious links. "
            "Main Features: URL feature extraction, risk confidence badge, explanation of flagged traits, scan history log, and safe browsing tips. "
            "Keywords: phishing detection, url classifier, malicious link, cyber safety, lexical features, threat analysis."
        ),
        "technologies": ["Python", "Machine Learning", "Flask", "Network Security", "MySQL", "JavaScript"],
    },
    {
        "title": "Password Strength Auditor and Encrypted Credential Vault",
        "domain": "Cyber Security",
        "description": (
            "[Historical Reference] Local-first security utility combining entropy-based password strength auditing "
            "with AES-encrypted personal note and credential storage protected by a master passphrase. "
            "Objectives: Promote strong authentication hygiene and demonstrate applied symmetric encryption. "
            "Main Features: Entropy meter, breach-pattern warnings, random passphrase generator, encrypted vault entries, and auto-lock timeout. "
            "Keywords: password auditor, credential vault, encryption, entropy score, authentication hygiene, cryptography."
        ),
        "technologies": ["Python", "Cryptography", "Authentication", "Flask", "MySQL", "Security"],
    },
    {
        "title": "Crop Yield Estimation and Fertilizer Recommendation System",
        "domain": "Data Analytics",
        "description": (
            "[Historical Reference] Agricultural decision-support tool analyzing soil NPK parameters, rainfall, "
            "temperature, and crop history to estimate expected yield and suggest balanced fertilizer schedules. "
            "Objectives: Support data-driven farming choices and reduce excess chemical fertilizer usage. "
            "Main Features: Soil input wizard, yield regression estimate, nutrient gap suggestions, seasonal crop comparison, and downloadable report. "
            "Keywords: crop yield, fertilizer recommendation, soil npk, agriculture analytics, rainfall forecast, farming."
        ),
        "technologies": ["Python", "Pandas", "Machine Learning", "MySQL", "Visualization", "Flask"],
    },
    {
        "title": "Smart Waste Segregation Guide and Recycling Tracker",
        "domain": "Data Analytics",
        "description": (
            "[Historical Reference] Sustainability web portal helping households and campuses sort wet, dry, e-waste, "
            "and hazardous materials while tracking monthly recycling diversion metrics. "
            "Objectives: Improve recycling accuracy and raise measurable environmental awareness on campus. "
            "Main Features: Item lookup guide, pickup schedule calendar, campus bin heatmap, monthly diversion charts, and awareness badges. "
            "Keywords: waste segregation, recycling tracker, e-waste, sustainability, landfill diversion, green campus."
        ),
        "technologies": ["Python", "Flask", "MySQL", "JavaScript", "Data Analysis", "Visualization"],
    },
    {
        "title": "Air Quality Index Monitoring and Health Advisory Dashboard",
        "domain": "IoT",
        "description": (
            "[Historical Reference] Environmental monitoring dashboard ingesting PM2.5, PM10, humidity, and gas sensor feeds "
            "to visualize real-time Air Quality Index levels with outdoor safety advisories. "
            "Objectives: Make hyper-local pollution trends understandable for campus communities. "
            "Main Features: Sensor data ingestion endpoint, threshold color bands, 24-hour trend graphs, health advisories, and station comparison. "
            "Keywords: air quality, aqi monitor, pm2.5, pollution dashboard, health advisory, sensor telemetry."
        ),
        "technologies": ["Python", "IoT", "Flask", "MySQL", "Visualization", "REST API"],
    },
    {
        "title": "Online Blood Donor Directory and Emergency Request Matcher",
        "domain": "Healthcare",
        "description": (
            "[Historical Reference] Volunteer donor coordination portal matching urgent blood-group requests "
            "with verified eligible donors filtered by city, locality, and last donation cooldown period. "
            "Objectives: Shorten emergency blood discovery time while respecting donor privacy controls. "
            "Main Features: Blood-group search, eligibility date tracker, emergency request board, consent-based contact flow, and donation logs. "
            "Keywords: blood donor, emergency request, blood group match, eligibility tracker, volunteer directory, healthcare."
        ),
        "technologies": ["Python", "Flask", "MySQL", "HTML", "CSS", "Authentication"],
    },
    {
        "title": "Digital Course Feedback Analyzer Using Sentiment Mining",
        "domain": "Machine Learning",
        "description": (
            "[Historical Reference] Academic feedback analysis tool that collects anonymous course evaluations "
            "and applies lexicon/ML sentiment scoring to summarize student strengths and pain points. "
            "Objectives: Turn hundreds of free-text feedback comments into concise actionable summaries. "
            "Main Features: Anonymous feedback form, polarity classification, topic keyword extraction, department trend charts, and PDF summary. "
            "Keywords: course feedback, sentiment analysis, nlp, polarity score, evaluation summary, opinion mining."
        ),
        "technologies": ["Python", "NLP", "Machine Learning", "Pandas", "MySQL", "Visualization"],
    },
    {
        "title": "Adaptive Quiz Practice Engine with Difficulty Progression",
        "domain": "Education Technology",
        "description": (
            "[Historical Reference] Interactive learning portal that dynamically adjusts question difficulty "
            "based on learner accuracy, response speed, and topic mastery scores. "
            "Objectives: Personalize exam preparation so students focus on weaker syllabus concepts. "
            "Main Features: Topic question bank, adaptive level scaling, instant explanation cards, mastery heatmap, and attempt history. "
            "Keywords: adaptive quiz, difficulty progression, mastery tracking, personalized learning, question bank, edtech."
        ),
        "technologies": ["Python", "Flask", "MySQL", "JavaScript", "HTML", "CSS"],
    },
    {
        "title": "Fake News Headline Checker Using TF-IDF Classification",
        "domain": "Machine Learning",
        "description": (
            "[Historical Reference] Text classification utility evaluating news headlines and short articles "
            "with TF-IDF vectorization and logistic regression to surface credibility indicators. "
            "Objectives: Encourage media literacy by explaining lexical patterns linked to sensationalist text. "
            "Main Features: Headline submission form, probability indicator, highlighted cue terms, disclaimer notice, and sample dataset stats. "
            "Keywords: fake news, tf-idf, text classification, credibility score, media literacy, nlp."
        ),
        "technologies": ["Python", "NLP", "Machine Learning", "Flask", "HTML", "CSS"],
    },
    {
        "title": "Intelligent Traffic Accident Hotspot Analysis Dashboard",
        "domain": "Data Analytics",
        "description": (
            "[Historical Reference] Civic safety analytics tool examining historical road accident datasets "
            "to map time-of-day peaks, weather correlations, and high-risk junction hotspots. "
            "Objectives: Support evidence-based road safety planning using interpretable visual summaries. "
            "Main Features: CSV incident import, time/weather filtering, severity heat charts, hotspot ranking table, and safety summary notes. "
            "Keywords: accident hotspot, road safety, traffic analytics, severity clustering, time-series, civic data."
        ),
        "technologies": ["Python", "Pandas", "Data Analysis", "Visualization", "MySQL", "Flask"],
    },
    {
        "title": "Smart Parking Slot Availability and Reservation System",
        "domain": "IoT",
        "description": (
            "[Historical Reference] Campus and mall parking portal tracking vacant slots, reservation windows, "
            "entry/exit timestamps, and peak occupancy analytics. "
            "Objectives: Reduce circling time for parking and streamline vehicle pass management. "
            "Main Features: Visual slot grid, advance slot booking, QR gate check-in, duration billing estimate, and occupancy reports. "
            "Keywords: smart parking, slot reservation, occupancy grid, qr gate, vehicle pass, iot parking."
        ),
        "technologies": ["Python", "Flask", "MySQL", "IoT", "JavaScript", "UI Design"],
    },
    {
        "title": "Retail Inventory Forecasting and Low-Stock Alert Portal",
        "domain": "Data Analytics",
        "description": (
            "[Historical Reference] Small-business inventory management dashboard monitoring SKU stock levels, "
            "supplier lead times, seasonal sales velocity, and automated reorder suggestions. "
            "Objectives: Prevent stockouts and reduce excess dead inventory for campus stores and retailers. "
            "Main Features: Product SKU CRUD, low-stock threshold alerts, moving-average forecast charts, supplier directory, and purchase log. "
            "Keywords: inventory forecast, low-stock alert, reorder point, sales velocity, supply chain, sku tracking."
        ),
        "technologies": ["Python", "Pandas", "MySQL", "Flask", "Visualization", "Database Design"],
    },
    {
        "title": "Freelance Micro-Project Marketplace for College Students",
        "domain": "Collaboration and Web Development",
        "description": (
            "[Historical Reference] Campus skills marketplace enabling departments and student clubs to post "
            "short-term design, coding, or content tasks with transparent milestones and portfolios. "
            "Objectives: Help students gain practical experience on verified campus micro-assignments. "
            "Main Features: Task listing board, skill filtering, bid/application notes, milestone checklist, and verified completion badges. "
            "Keywords: student marketplace, micro-project, freelance task, campus gigs, milestone tracker, portfolio."
        ),
        "technologies": ["Python", "Flask", "MySQL", "HTML", "CSS", "UI Design"],
    },
    {
        "title": "Cloud Backup Metadata Verifier and File Integrity Monitor",
        "domain": "Cloud Computing",
        "description": (
            "[Historical Reference] File integrity utility that computes SHA-256 checksum manifests for backed-up "
            "folders, tracks version snapshots, and alerts administrators on unexpected tampering or corruption. "
            "Objectives: Provide verifiable backup integrity without storing sensitive document contents externally. "
            "Main Features: Checksum manifest generator, diff detector, snapshot timeline, integrity status report, and alert history. "
            "Keywords: file integrity, checksum monitor, sha-256, backup verifier, snapshot audit, cloud storage."
        ),
        "technologies": ["Python", "Cryptography", "Cloud Computing", "Flask", "MySQL", "Testing"],
    },
    {
        "title": "Braille Text Converter and Screen-Reader Friendly Study Hub",
        "domain": "Education Technology",
        "description": (
            "[Historical Reference] Accessible learning web tool converting plain academic study notes into "
            "Unicode Braille output with keyboard-first navigation and high-contrast reading modes. "
            "Objectives: Improve digital study-material accessibility for visually impaired students. "
            "Main Features: Plain-text to Braille translation, reverse decoding, ARIA landmarks, high-contrast toggle, and downloadable note export. "
            "Keywords: braille converter, accessibility, screen reader, assistive technology, inclusive learning, aria."
        ),
        "technologies": ["Python", "Flask", "HTML", "CSS", "JavaScript", "UX Design"],
    },
    {
        "title": "Automated Software Bug Tracker and Sprint Velocity Board",
        "domain": "Collaboration and Web Development",
        "description": (
            "[Historical Reference] Lightweight issue-tracking tool tailored for academic software engineering teams "
            "to log bugs, assign severities, link commits/notes, and review sprint completion metrics. "
            "Objectives: Teach disciplined issue lifecycle tracking without complex enterprise tool overhead. "
            "Main Features: Issue workflow states, severity tagging, assignee filtering, reproducible-step template, and burndown summary. "
            "Keywords: bug tracker, issue management, sprint velocity, severity triage, software engineering, debugging."
        ),
        "technologies": ["Python", "Flask", "MySQL", "Git", "Testing", "Software Engineering"],
    },
    {
        "title": "Scholarship Eligibility Finder and Application Deadline Reminder",
        "domain": "Education Technology",
        "description": (
            "[Historical Reference] Student support portal aggregating merit, income, and department scholarships "
            "with rule-based eligibility filtering, document checklists, and deadline countdown alerts. "
            "Objectives: Ensure eligible students never miss scholarship opportunities due to scattered notices. "
            "Main Features: Profile-based eligibility filter, required document checklist, saved bookmarks, deadline reminders, and admin catalog updates. "
            "Keywords: scholarship finder, eligibility filter, deadline reminder, financial aid, student portal, checklist."
        ),
        "technologies": ["Python", "Flask", "MySQL", "HTML", "CSS", "JavaScript"],
    },
]


def seed_reference_projects():
    admin = db.query_one(
        "SELECT id, email FROM users WHERE role = 'admin' AND status = 'approved' ORDER BY id ASC LIMIT 1"
    )
    if not admin:
        print("[!] No approved administrator account found. Run `python seed_admin.py` first.")
        sys.exit(1)

    owner_id = admin["id"]
    inserted_count = 0
    skipped_count = 0
    skills_inserted = 0

    existing_total_before = db.query_one("SELECT COUNT(*) as cnt FROM projects")["cnt"]

    with db.transaction() as tx:
        for proj in HISTORICAL_REFERENCE_PROJECTS:
            title = proj["title"].strip()
            existing = tx.query_one(
                "SELECT id FROM projects WHERE LOWER(title) = %s",
                (title.lower(),),
            )
            if existing:
                pid = existing["id"]
                skipped_count += 1
            else:
                pid = tx.execute(
                    """INSERT INTO projects
                       (owner_id, title, description, domain, max_members, status, is_published)
                       VALUES (%s, %s, %s, %s, 4, 'closed', 0)""",
                    (owner_id, title, proj["description"].strip(), proj["domain"].strip()),
                )
                inserted_count += 1

            for tech in proj["technologies"]:
                clean_tech = tech.strip()
                if not clean_tech:
                    continue
                exists_sk = tx.query_one(
                    "SELECT id FROM project_required_skills WHERE project_id = %s AND LOWER(skill_name) = %s",
                    (pid, clean_tech.lower()),
                )
                if not exists_sk:
                    tx.execute(
                        "INSERT INTO project_required_skills (project_id, skill_name) VALUES (%s, %s)",
                        (pid, clean_tech),
                    )
                    skills_inserted += 1

    existing_total_after = db.query_one("SELECT COUNT(*) as cnt FROM projects")["cnt"]
    print("=" * 72)
    print(" HISTORICAL SENIOR PROJECT REFERENCE SEED SUMMARY")
    print("=" * 72)
    print(f" Active DB Engine : {db.active_engine}")
    print(f" Archive Owner    : Admin ID {owner_id} (zero fake student records)")
    print(f" Inserted         : {inserted_count}")
    print(f" Skipped (Exists) : {skipped_count}")
    print(f" Tech Skills Added: {skills_inserted}")
    print(f" Projects Before  : {existing_total_before}")
    print(f" Projects After   : {existing_total_after}")
    print("=" * 72)
    return {
        "inserted": inserted_count,
        "skipped": skipped_count,
        "skills_inserted": skills_inserted,
        "before": existing_total_before,
        "after": existing_total_after,
    }


if __name__ == "__main__":
    seed_reference_projects()
