"""
Data seeder for Student Project Finder & Originality Checker.
Populates 15 students (Approved, Pending, Rejected), 10 active collaborative projects,
and 20 total comprehensive projects for the Originality / Reality Checker.
"""
import os
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash
from db import db

load_dotenv()

def seed_demo():
    print("[*] Checking admin account...")
    demo_admin_email = (os.getenv("DEMO_ADMIN_EMAIL") or os.getenv("ADMIN_EMAIL") or "admin@college.edu").strip().lower()
    demo_admin_password = os.getenv("DEMO_ADMIN_PASSWORD") or os.getenv("ADMIN_PASSWORD") or ""
    admin = db.query_one("SELECT id, role FROM users WHERE LOWER(email) = %s", (demo_admin_email,))
    if not admin:
        if demo_admin_password:
            admin_pw = generate_password_hash(demo_admin_password)
            default_username = demo_admin_email.split("@")[0]
            db.execute(
                "INSERT INTO users (email, username, password_hash, role, status, email_verified) VALUES (%s, %s, %s, 'admin', 'approved', 1)",
                (demo_admin_email, default_username, admin_pw)
            )
            print(f"[+] Admin account seeded: {demo_admin_email}")
        else:
            print("[!] Admin account not seeded: set ADMIN_EMAIL/ADMIN_PASSWORD (or DEMO_ADMIN_PASSWORD) in .env first.")
    else:
        print(f"[+] Existing account preserved for: {demo_admin_email} (role: {admin.get('role')})")

    print("[*] Seeding 17 student profiles (Approved, Pending, and Rejected)...")
    student_pw = generate_password_hash("Student@2026")

    students = [
        # --- 12 APPROVED STUDENTS ---
        {
            "name": "Alex Chen",
            "email": "alex@student.edu",
            "register_number": "REG-21CS001",
            "password": student_pw,
            "department": "Computer Science & Engineering",
            "semester": 6,
            "section": "A",
            "bio": "Enthusiastic full-stack and ML developer focused on intelligent NLP systems and microservices.",
            "interests": "Machine Learning, Backend Architecture, Cloud Computing",
            "skills": ["Python", "Flask", "Machine Learning", "MySQL", "Docker", "PyTorch"],
            "status": "approved"
        },
        {
            "name": "Maya Patel",
            "email": "maya@student.edu",
            "register_number": "REG-21IT002",
            "password": student_pw,
            "department": "Information Technology",
            "semester": 6,
            "section": "B",
            "bio": "Frontend designer and developer passionate about responsive UI/UX, accessibility, and modern web apps.",
            "interests": "Frontend Development, UI/UX Design, Accessibility",
            "skills": ["JavaScript", "HTML", "CSS", "UI/UX", "React", "Flask"],
            "status": "approved"
        },
        {
            "name": "Liam Davis",
            "email": "liam@student.edu",
            "register_number": "REG-21DS003",
            "password": student_pw,
            "department": "Data Science",
            "semester": 6,
            "section": "A",
            "bio": "Data science researcher working on NLP, data pipelines, biomedical informatics, and vector embeddings.",
            "interests": "Natural Language Processing, Deep Learning, Big Data",
            "skills": ["Python", "Machine Learning", "PyTorch", "SQL", "Pandas", "NumPy"],
            "status": "approved"
        },
        {
            "name": "Pooja Sharma",
            "email": "pooja@student.edu",
            "register_number": "REG-21CS004",
            "password": student_pw,
            "department": "Computer Science & Engineering",
            "semester": 6,
            "section": "A",
            "bio": "Full-stack engineer passionate about team collaboration platforms, database architecture, and algorithms.",
            "interests": "Web Apps, Database Design, System Security",
            "skills": ["Python", "Flask", "JavaScript", "SQL", "Git", "React"],
            "status": "approved"
        },
        {
            "name": "Aarav Sharma",
            "email": "aarav.sharma@student.edu",
            "register_number": "REG-21AI005",
            "password": student_pw,
            "department": "Artificial Intelligence & Data Science",
            "semester": 6,
            "section": "B",
            "bio": "Autonomous systems and computer vision enthusiast building edge AI solutions and robotic perception.",
            "interests": "Computer Vision, Robotics, Edge AI, Autonomous Navigation",
            "skills": ["Python", "OpenCV", "PyTorch", "ROS", "C++", "TensorFlow"],
            "status": "approved"
        },
        {
            "name": "Ananya Iyer",
            "email": "ananya.iyer@student.edu",
            "register_number": "REG-21IS006",
            "password": student_pw,
            "department": "Information Science & Engineering",
            "semester": 6,
            "section": "A",
            "bio": "Cybersecurity researcher concentrating on network forensics, zero-trust infrastructure, and cryptography.",
            "interests": "Cybersecurity, Cryptography, Penetration Testing, Cloud Security",
            "skills": ["Python", "Linux", "Network Security", "Cryptography", "Wireshark", "Docker"],
            "status": "approved"
        },
        {
            "name": "Rohan Kulkarni",
            "email": "rohan.kulkarni@student.edu",
            "register_number": "REG-21EC007",
            "password": student_pw,
            "department": "Electronics & Communication",
            "semester": 6,
            "section": "C",
            "bio": "Embedded systems developer with experience in microcontrollers, IoT sensor mesh networks, and smart grids.",
            "interests": "Internet of Things, Embedded Systems, Microgrid Technology",
            "skills": ["C++", "Embedded C", "IoT", "Arduino", "MQTT", "Python"],
            "status": "approved"
        },
        {
            "name": "Sneha Reddy",
            "email": "sneha.reddy@student.edu",
            "register_number": "REG-21SE008",
            "password": student_pw,
            "department": "Software Engineering",
            "semester": 6,
            "section": "A",
            "bio": "DevOps enthusiast and backend architect focused on container orchestration, CI/CD, and high-availability systems.",
            "interests": "Distributed Systems, Kubernetes, Cloud Architecture, DevOps",
            "skills": ["Java", "Docker", "Kubernetes", "AWS", "Go", "PostgreSQL"],
            "status": "approved"
        },
        {
            "name": "Kavya Nair",
            "email": "kavya.nair@student.edu",
            "register_number": "REG-21CS009",
            "password": student_pw,
            "department": "Computer Science & Engineering",
            "semester": 6,
            "section": "B",
            "bio": "FinTech and distributed ledger researcher exploring smart contracts, decentralized identities, and cryptography.",
            "interests": "Blockchain, Smart Contracts, FinTech, Solidity",
            "skills": ["Solidity", "JavaScript", "Ethereum", "Web3.js", "Python", "SQL"],
            "status": "approved"
        },
        {
            "name": "Vikram Malhotra",
            "email": "vikram.malhotra@student.edu",
            "register_number": "REG-21IT010",
            "password": student_pw,
            "department": "Information Technology",
            "semester": 6,
            "section": "C",
            "bio": "Full-stack cloud developer specializing in REST APIs, payment gateways, and algorithmic financial tools.",
            "interests": "Financial Engineering, API Development, Serverless Architecture",
            "skills": ["Python", "FastAPI", "React", "PostgreSQL", "Docker", "Redis"],
            "status": "approved"
        },

        # --- 3 PENDING STUDENTS (FOR ADMIN APPROVAL TESTING) ---
        {
            "name": "Johnathan Hayes",
            "email": "john.pending@student.edu",
            "register_number": "REG-22EE011",
            "password": student_pw,
            "department": "Electrical Engineering",
            "semester": 4,
            "section": "C",
            "bio": "Second-year electrical engineering student interested in smart battery management systems.",
            "interests": "IoT, Embedded Systems, Circuit Design",
            "skills": ["C++", "Arduino", "MATLAB"],
            "status": "pending"
        },
        {
            "name": "Divya Menon",
            "email": "divya.menon@student.edu",
            "register_number": "REG-22CS012",
            "password": student_pw,
            "department": "Computer Science & Engineering",
            "semester": 4,
            "section": "B",
            "bio": "Aspiring mobile app developer seeking to collaborate on cross-platform campus student projects.",
            "interests": "Mobile Development, Flutter, UI Design",
            "skills": ["Flutter", "Dart", "Firebase", "UI/UX"],
            "status": "pending"
        },
        {
            "name": "Karthik Verma",
            "email": "karthik.verma@student.edu",
            "register_number": "REG-22DS013",
            "password": student_pw,
            "department": "Data Science",
            "semester": 4,
            "section": "A",
            "bio": "Undergraduate student passionate about data mining, statistics, and machine learning visualization.",
            "interests": "Data Analytics, Business Intelligence, Python",
            "skills": ["Python", "R", "SQL", "Tableau"],
            "status": "pending"
        },

        # --- 2 REJECTED STUDENTS (FOR STATUS & WORKFLOW GOVERNANCE TESTING) ---
        {
            "name": "Rahul Deshmukh",
            "email": "rahul.deshmukh@student.edu",
            "register_number": "REG-20ME014",
            "password": student_pw,
            "department": "Mechanical Engineering",
            "semester": 8,
            "section": "A",
            "bio": "Graduating senior requesting cross-department project access.",
            "interests": "Thermodynamics, CAD Modeling, Robotics",
            "skills": ["AutoCAD", "SolidWorks", "MATLAB"],
            "status": "rejected"
        },
        {
            "name": "Meera Joshi",
            "email": "meera.joshi@student.edu",
            "register_number": "REG-20BT015",
            "password": student_pw,
            "department": "Biotechnology",
            "semester": 8,
            "section": "B",
            "bio": "Biotech researcher interested in computational biology pipelines.",
            "interests": "Bioinformatics, Genomics, Python",
            "skills": ["BioPython", "R", "Perl"],
            "status": "rejected"
        },
        {
            "name": "Varshitha R",
            "email": "varshitha@student.edu",
            "username": "varshitha_r",
            "register_number": "U18GH24S0151",
            "password": student_pw,
            "department": "BCA",
            "semester": 6,
            "section": "A",
            "bio": "Student focused on UI/UX & Frontend Design, responsive web interfaces, and Figma prototyping.",
            "interests": "UI/UX & Frontend Design",
            "skills": ["HTML", "CSS", "JavaScript", "UI Design", "Figma"],
            "status": "approved"
        },
        {
            "name": "Thanushree R",
            "email": "thanushree@student.edu",
            "username": "thanushree_r",
            "register_number": "U18GH24S0152",
            "password": student_pw,
            "department": "BCA",
            "semester": 6,
            "section": "A",
            "bio": "Student focused on Data Analytics, Python backends, MySQL databases, and interactive web UI.",
            "interests": "Data Analytics, Python, Frontend Development",
            "skills": ["Python", "Pandas", "MySQL", "Data Analysis", "Visualization", "CSS", "JavaScript"],
            "status": "approved"
        }
    ]

    student_ids = {}

    for s in students:
        status = s.get("status", "approved")
        reg_no = s.get("register_number")
        uname = s.get("username") or s["email"].split("@")[0].lower()
        existing = db.query_one("SELECT id FROM users WHERE email = %s", (s["email"],))
        if existing:
            uid = existing["id"]
            # Preserve existing user status, password, and details on re-runs
        else:
            uid = db.execute(
                "INSERT INTO users (email, username, register_number, password_hash, role, status, email_verified) VALUES (%s, %s, %s, %s, %s, %s, 1)",
                (s["email"], uname, reg_no, s["password"], "student", status)
            )

        student_ids[s["email"]] = uid

        # Insert profile only if missing (never overwrite existing student profile edits)
        prof = db.query_one("SELECT id FROM student_profiles WHERE user_id = %s", (uid,))
        if not prof:
            db.execute(
                """INSERT INTO student_profiles (user_id, name, department, semester, section, bio, interests)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (uid, s["name"], s["department"], s["semester"], s["section"], s["bio"], s["interests"])
            )

        # Upsert individual skills
        for skill_name in s["skills"]:
            clean_skill = skill_name.strip()
            existing_skill = db.query_one(
                "SELECT id FROM student_skills WHERE user_id = %s AND LOWER(skill_name) = %s",
                (uid, clean_skill.lower())
            )
            if not existing_skill:
                db.execute(
                    "INSERT INTO student_skills (user_id, skill_name) VALUES (%s, %s)",
                    (uid, clean_skill)
                )

    print(f"[+] Successfully seeded {len(students)} student accounts (12 Approved, 3 Pending, 2 Rejected).")

    # -------------------------------------------------------------------------
    # 20 COMPREHENSIVE PROJECTS
    # (10 Active Collaborative Student Projects + 10 Reality Checker Benchmark Projects)
    # -------------------------------------------------------------------------
    print("[*] Seeding 20 projects for collaboration and Originality/Reality Checker...")

    alex_id = student_ids["alex@student.edu"]
    maya_id = student_ids["maya@student.edu"]
    liam_id = student_ids["liam@student.edu"]
    pooja_id = student_ids["pooja@student.edu"]
    aarav_id = student_ids["aarav.sharma@student.edu"]
    ananya_id = student_ids["ananya.iyer@student.edu"]
    rohan_id = student_ids["rohan.kulkarni@student.edu"]
    sneha_id = student_ids["sneha.reddy@student.edu"]
    kavya_id = student_ids["kavya.nair@student.edu"]
    vikram_id = student_ids["vikram.malhotra@student.edu"]

    projects_data = [
        # --- PROJECT 1: AI Resume Screening (Owner: Alex) ---
        {
            "owner_id": alex_id,
            "title": "AI Resume Screening & Ranking Engine",
            "domain": "Artificial Intelligence",
            "description": "An intelligent resume evaluation system that parses candidate CVs, extracts technical proficiencies, and matches against job requirement descriptors using cosine similarity and NLP embeddings.",
            "max_members": 4,
            "status": "open",
            "skills": ["Python", "Flask", "Machine Learning", "MySQL", "Docker"],
            "tasks": [
                {"title": "Design Resume Parser Regex", "desc": "Extract phone, email, and education sections reliably", "assigned_to": alex_id, "status": "completed", "priority": "high"},
                {"title": "Implement TF-IDF & Cosine Matcher", "desc": "Calculate match score between resume and job description", "assigned_to": None, "status": "in_progress", "priority": "high"},
                {"title": "Build Results Dashboard UI", "desc": "Show similarity breakdown and radar chart", "assigned_to": None, "status": "to_do", "priority": "medium"}
            ]
        },

        # --- PROJECT 2: Smart Campus Event Navigator (Owner: Maya) ---
        {
            "owner_id": maya_id,
            "title": "Smart Campus Event Navigator",
            "domain": "Web Development",
            "description": "Interactive web platform to discover, RSVP, and navigate workshops, technical seminars, and cultural fests happening across college departments in real time.",
            "max_members": 3,
            "status": "open",
            "skills": ["JavaScript", "HTML", "CSS", "UI/UX", "Flask"],
            "tasks": [
                {"title": "Draft UI Wireframes", "desc": "Create responsive cards for campus events", "assigned_to": maya_id, "status": "completed", "priority": "high"},
                {"title": "Build RSVP API endpoints", "desc": "Flask routes for event registration and seat limits", "assigned_to": None, "status": "to_do", "priority": "high"}
            ]
        },

        # --- PROJECT 3: Automated Code Plagiarism & Concept Similarity Detector (Owner: Pooja) ---
        {
            "owner_id": pooja_id,
            "title": "Automated Code Plagiarism & Concept Similarity Detector",
            "domain": "Natural Language Processing",
            "description": "Academic plagiarism detection tool utilizing Abstract Syntax Tree (AST) tokenization and Jaccard word-token similarity to identify conceptual duplication across student source code submissions.",
            "max_members": 4,
            "status": "open",
            "skills": ["Python", "Flask", "SQL", "Git", "Machine Learning"],
            "teammates": [aarav_id, sneha_id],
            "tasks": [
                {"title": "AST Parser Pipeline", "desc": "Generate normalized token streams from Python and C++ source files", "assigned_to": pooja_id, "status": "completed", "priority": "high"},
                {"title": "Token Shingling Algorithm", "desc": "Compute k-gram Jaccard overlap matrices for batch comparisons", "assigned_to": aarav_id, "status": "in_progress", "priority": "high"},
                {"title": "Discreet Audit Report View", "desc": "Provide side-by-side token highlight comparison without leaking source code", "assigned_to": sneha_id, "status": "to_do", "priority": "medium"}
            ]
        },

        # --- PROJECT 4: IoT-Based Smart Campus Energy & Microgrid Monitoring (Owner: Rohan) ---
        {
            "owner_id": rohan_id,
            "title": "IoT-Based Smart Campus Energy & Microgrid Monitoring",
            "domain": "Internet of Things",
            "description": "A distributed wireless IoT sensor network deploying ESP32 and MQTT brokers to monitor solar rooftop power generation, classroom energy dissipation, and automated relay cutoffs.",
            "max_members": 4,
            "status": "open",
            "skills": ["C++", "IoT", "Arduino", "MQTT", "Python", "Flask"],
            "teammates": [maya_id],
            "tasks": [
                {"title": "MQTT Broker Setup", "desc": "Configure Mosquitto broker with TLS encryption on edge gateway", "assigned_to": rohan_id, "status": "completed", "priority": "high"},
                {"title": "Energy Consumption Telemetry", "desc": "Read current transducer values and push to time-series DB", "assigned_to": rohan_id, "status": "in_progress", "priority": "medium"},
                {"title": "Real-Time Telemetry Dashboard", "desc": "Responsive web charts displaying campus power metrics", "assigned_to": maya_id, "status": "to_do", "priority": "medium"}
            ]
        },

        # --- PROJECT 5: Decentralized Academic Credential Verification on Blockchain (Owner: Kavya) ---
        {
            "owner_id": kavya_id,
            "title": "Decentralized Academic Credential Verification on Blockchain",
            "domain": "Blockchain & Security",
            "description": "Tamper-proof academic diploma and grade sheet issuing protocol built on Ethereum smart contracts, enabling instant one-click credential verification by employers without intermediary fees.",
            "max_members": 3,
            "status": "open",
            "skills": ["Solidity", "JavaScript", "Ethereum", "Web3.js", "Python"],
            "teammates": [ananya_id],
            "tasks": [
                {"title": "Smart Contract Architecture", "desc": "ERC-721 soulbound token contract for student graduation degrees", "assigned_to": kavya_id, "status": "completed", "priority": "high"},
                {"title": "IPFS Metadata Pinning", "desc": "Store encrypted diploma JSON documents on IPFS cluster", "assigned_to": ananya_id, "status": "in_progress", "priority": "medium"},
                {"title": "Verifier Portal Web App", "desc": "Public verification page taking transaction hash or QR code", "assigned_to": None, "status": "to_do", "priority": "medium"}
            ]
        },

        # --- PROJECT 6: Hospital Patient Health Triage & Early Sepsis Predictor (Owner: Liam) ---
        {
            "owner_id": liam_id,
            "title": "Hospital Patient Health Triage & Early Sepsis Predictor",
            "domain": "Healthcare Analytics",
            "description": "Clinical decision support software utilizing recurrent neural networks to evaluate vital signs, arterial blood gases, and lab markers for early warning identification of patient sepsis deterioration.",
            "max_members": 4,
            "status": "open",
            "skills": ["Python", "Machine Learning", "PyTorch", "SQL", "Pandas"],
            "teammates": [aarav_id],
            "tasks": [
                {"title": "PhysioNet Data Preprocessing", "desc": "Clean and normalize hourly ICU patient vital signs", "assigned_to": liam_id, "status": "completed", "priority": "high"},
                {"title": "LSTM Model Training", "desc": "Train temporal recurrent network to forecast sepsis onset 6 hours prior", "assigned_to": liam_id, "status": "in_progress", "priority": "high"},
                {"title": "Clinician Alert Interface", "desc": "Color-coded triage dashboard with risk score progression", "assigned_to": aarav_id, "status": "to_do", "priority": "medium"}
            ]
        },

        # --- PROJECT 7: Autonomous Drone Path Planning for Precision Agriculture (Owner: Aarav) ---
        {
            "owner_id": aarav_id,
            "title": "Autonomous Drone Path Planning for Precision Agriculture",
            "domain": "Robotics & Vision",
            "description": "Unmanned aerial vehicle waypoint path optimization algorithm paired with multispectral camera imagery analysis to estimate crop vegetative vigor (NDVI) and detect weed clusters.",
            "max_members": 3,
            "status": "open",
            "skills": ["Python", "OpenCV", "PyTorch", "ROS", "C++"],
            "teammates": [rohan_id],
            "tasks": [
                {"title": "A* Waypoint Flight Path Planner", "desc": "Generate battery-optimal lawnmower survey flight paths over field polygons", "assigned_to": aarav_id, "status": "completed", "priority": "high"},
                {"title": "NDVI Color Spectral Indexing", "desc": "Convert multispectral drone images to plant vigor heatmap", "assigned_to": aarav_id, "status": "in_progress", "priority": "medium"},
                {"title": "Companion Computer Flight Link", "desc": "MAVLink communication between Raspberry Pi and flight controller", "assigned_to": rohan_id, "status": "to_do", "priority": "medium"}
            ]
        },

        # --- PROJECT 8: Zero-Trust Cloud Infrastructure & Security Compliance Engine (Owner: Ananya) ---
        {
            "owner_id": ananya_id,
            "title": "Zero-Trust Cloud Infrastructure & Automated Security Compliance Engine",
            "domain": "Cybersecurity",
            "description": "Continuous cloud security posture management daemon that inspects infrastructure-as-code manifests, AWS IAM policies, and VPC routing rules against CIS benchmark security standards.",
            "max_members": 3,
            "status": "open",
            "skills": ["Python", "Linux", "Network Security", "Cryptography", "Docker", "AWS"],
            "teammates": [sneha_id],
            "tasks": [
                {"title": "CIS Benchmark Rule Engine", "desc": "Implement automated evaluation checks for IAM privilege escalation", "assigned_to": ananya_id, "status": "completed", "priority": "high"},
                {"title": "Terraform Scan Plugin", "desc": "Static analysis linter detecting open S3 buckets and unencrypted disks", "assigned_to": sneha_id, "status": "in_progress", "priority": "high"},
                {"title": "Audit Remediation Bot", "desc": "Generate automated PRs containing secure configuration fixes", "assigned_to": None, "status": "to_do", "priority": "medium"}
            ]
        },

        # --- PROJECT 9: High-Throughput Distributed Microservices Task Scheduler (Owner: Sneha) ---
        {
            "owner_id": sneha_id,
            "title": "High-Throughput Distributed Microservices Task Scheduler",
            "domain": "Cloud Computing",
            "description": "Fault-tolerant distributed job queue engine implementing Raft consensus, priority worker leasing, dead-letter redrive, and dynamic worker autoscaling over Kubernetes clusters.",
            "max_members": 4,
            "status": "open",
            "skills": ["Java", "Docker", "Kubernetes", "AWS", "Go", "PostgreSQL"],
            "teammates": [vikram_id],
            "tasks": [
                {"title": "Leader Election Protocol", "desc": "Raft quorum consensus for scheduler master node failover", "assigned_to": sneha_id, "status": "completed", "priority": "high"},
                {"title": "Worker Heartbeat & Task Leasing", "desc": "Redis-backed heartbeat monitoring with automatic job reclamation", "assigned_to": vikram_id, "status": "in_progress", "priority": "high"},
                {"title": "Benchmark Stress Suite", "desc": "Load test 100,000 tasks/sec throughput under network partition", "assigned_to": sneha_id, "status": "to_do", "priority": "medium"}
            ]
        },

        # --- PROJECT 10: Algorithmic Crypto & Stock Portfolio Rebalancing System (Owner: Vikram) ---
        {
            "owner_id": vikram_id,
            "title": "Algorithmic Crypto & Stock Portfolio Rebalancing System",
            "domain": "FinTech",
            "description": "Quantitative investment automation engine that calculates modern portfolio theory efficient frontiers, monitors tracking errors, and executes automated multi-asset rebalancing orders.",
            "max_members": 3,
            "status": "open",
            "skills": ["Python", "FastAPI", "React", "PostgreSQL", "SQL", "Pandas"],
            "teammates": [kavya_id],
            "tasks": [
                {"title": "Markowitz Efficient Frontier Optimizer", "desc": "Quadratic programming algorithm to determine optimal risk-return weights", "assigned_to": vikram_id, "status": "completed", "priority": "high"},
                {"title": "Exchange API Order Routing", "desc": "Async broker connector for automated limit order placement", "assigned_to": kavya_id, "status": "in_progress", "priority": "medium"},
                {"title": "Historical Backtesting Engine", "desc": "Simulate 5-year returns accounting for slippage and trading fees", "assigned_to": None, "status": "to_do", "priority": "medium"}
            ]
        },

        # --- 10 ADDITIONAL PROJECTS FOR REALITY / ORIGINALITY CHECKER ---
        # --- PROJECT 11: Medical Image Segmentation (Owner: Liam) ---
        {
            "owner_id": liam_id,
            "title": "Deep Learning Medical Image Segmentation for Lung Tumor Detection",
            "domain": "Healthcare Analytics",
            "description": "High-resolution CT scan analysis utilizing 3D U-Net convolutional neural networks to detect and segment pulmonary nodules and early-stage lung tumors with dice coefficient validation.",
            "max_members": 4,
            "status": "closed",
            "skills": ["Python", "PyTorch", "OpenCV", "Deep Learning", "Pandas"]
        },

        # --- PROJECT 12: Fraud Detection with Graph Neural Networks (Owner: Kavya) ---
        {
            "owner_id": kavya_id,
            "title": "E-Commerce Real-Time Fraud Detection using Graph Neural Networks",
            "domain": "FinTech",
            "description": "Real-time fraud detection pipeline analyzing card transactions, graph-based node clustering for multi-account syndicates, and anomalous transaction scoring with low latency.",
            "max_members": 3,
            "status": "closed",
            "skills": ["Python", "Graph Neural Networks", "Machine Learning", "SQL", "Docker"]
        },

        # --- PROJECT 13: Smart City Traffic Congestion Forecasting (Owner: Rohan) ---
        {
            "owner_id": rohan_id,
            "title": "Smart City Traffic Congestion Forecasting and Dynamic Signal Control",
            "domain": "Internet of Things",
            "description": "Edge video analytics and deep reinforcement learning dynamically regulating municipal traffic lights based on queue lengths, vehicle velocity, and emergency vehicle preemption.",
            "max_members": 4,
            "status": "closed",
            "skills": ["Python", "IoT", "OpenCV", "Reinforcement Learning", "C++"]
        },

        # --- PROJECT 14: Automated API Vulnerability Scanner (Owner: Ananya) ---
        {
            "owner_id": ananya_id,
            "title": "Automated Vulnerability Scanner & Penetration Testing Bot for Web APIs",
            "domain": "Cybersecurity",
            "description": "Black-box REST and GraphQL vulnerability scanner identifying SQL injection, cross-site scripting, broken object-level authorization (BOLA), and IDOR security vulnerabilities.",
            "max_members": 3,
            "status": "closed",
            "skills": ["Python", "Network Security", "Linux", "Penetration Testing", "Docker"]
        },

        # --- PROJECT 15: Soil Moisture & Crop Disease Diagnostic Mobile Assistant (Owner: Aarav) ---
        {
            "owner_id": aarav_id,
            "title": "Soil Moisture & Crop Disease Diagnostic Mobile Assistant",
            "domain": "Smart Agriculture",
            "description": "Offline-first progressive web app using camera leaf snapshots to diagnose plant blight and leaf rust while streaming LoRaWAN soil moisture and NPK sensor readings.",
            "max_members": 3,
            "status": "closed",
            "skills": ["Python", "Computer Vision", "IoT", "Mobile Development", "TensorFlow"]
        },

        # --- PROJECT 16: Federated Learning for Collaborative Healthcare (Owner: Alex) ---
        {
            "owner_id": alex_id,
            "title": "Federated Learning Framework for Privacy-Preserving Collaborative Healthcare",
            "domain": "Artificial Intelligence",
            "description": "Decentralized machine learning framework training diagnostic models across distributed hospital client nodes without centralizing confidential patient electronic health records (EHR).",
            "max_members": 4,
            "status": "closed",
            "skills": ["Python", "PyTorch", "Federated Learning", "Machine Learning", "Docker"]
        },

        # --- PROJECT 17: Voice Assistant & Sign Language Translation (Owner: Maya) ---
        {
            "owner_id": maya_id,
            "title": "Real-Time Voice Assistant & Sign Language Translation System",
            "domain": "Accessibility",
            "description": "Bidirectional communication tool transforming sign language gestures captured on webcam into synthesized speech, and spoken audio into animated 3D avatar gestures.",
            "max_members": 3,
            "status": "closed",
            "skills": ["Python", "JavaScript", "OpenCV", "MediaPipe", "UI/UX"]
        },

        # --- PROJECT 18: Green Cloud Resource Optimization (Owner: Sneha) ---
        {
            "owner_id": sneha_id,
            "title": "Green Cloud Resource Optimization & Carbon Emission Analytics Platform",
            "domain": "Cloud Computing",
            "description": "Datacenter workload orchestrator predicting carbon intensity of regional power grids to schedule batch computing jobs during periods of peak renewable solar and wind supply.",
            "max_members": 4,
            "status": "closed",
            "skills": ["Python", "Kubernetes", "Docker", "AWS", "Data Analytics"]
        },

        # --- PROJECT 19: Peer-to-Peer Renewable Solar Energy Trading Microgrid (Owner: Pooja) ---
        {
            "owner_id": pooja_id,
            "title": "Peer-to-Peer Renewable Solar Energy Trading Microgrid",
            "domain": "Clean Energy",
            "description": "Smart contract trading protocol allowing residential solar panel owners to sell surplus kilowatt-hours to neighboring buildings over a local distribution network with dynamic pricing.",
            "max_members": 3,
            "status": "closed",
            "skills": ["Solidity", "Python", "Ethereum", "Smart Contracts", "SQL"]
        },

        # --- PROJECT 20: Mental Health Sentiment Monitor & Conversational Support Agent (Owner: Vikram) ---
        {
            "owner_id": vikram_id,
            "title": "Mental Health Sentiment Monitor & Conversational Support Agent",
            "domain": "Natural Language Processing",
            "description": "Empathetic conversational agent employing transformer sentiment models, cognitive behavioral therapy (CBT) reflection prompts, and emergency distress escalation protocols.",
            "max_members": 3,
            "status": "closed",
            "skills": ["Python", "Natural Language Processing", "Flask", "React", "SQL"]
        }
    ]

    for p in projects_data:
        existing_p = db.query_one("SELECT id FROM projects WHERE title = %s", (p["title"],))
        if not existing_p:
            pid = db.execute(
                """INSERT INTO projects (owner_id, title, domain, description, max_members, status)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (p["owner_id"], p["title"], p["domain"], p["description"], p["max_members"], p["status"])
            )
        else:
            pid = existing_p["id"]
            # Preserve existing project details, status, and capacity on re-runs

        # Ensure owner is registered in team_members
        owner_member = db.query_one(
            "SELECT id FROM team_members WHERE project_id = %s AND student_id = %s",
            (pid, p["owner_id"])
        )
        if not owner_member:
            db.execute(
                "INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'owner')",
                (pid, p["owner_id"])
            )

        # Add additional teammates if specified
        for tm_id in p.get("teammates", []):
            existing_tm = db.query_one(
                "SELECT id FROM team_members WHERE project_id = %s AND student_id = %s",
                (pid, tm_id)
            )
            if not existing_tm:
                db.execute(
                    "INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'Member')",
                    (pid, tm_id)
                )

        # Add project required skills
        for req in p["skills"]:
            clean_req = req.strip()
            existing_req = db.query_one(
                "SELECT id FROM project_required_skills WHERE project_id = %s AND LOWER(skill_name) = %s",
                (pid, clean_req.lower())
            )
            if not existing_req:
                db.execute(
                    "INSERT INTO project_required_skills (project_id, skill_name) VALUES (%s, %s)",
                    (pid, clean_req)
                )

        # Add tasks if specified
        for t in p.get("tasks", []):
            existing_task = db.query_one(
                "SELECT id FROM tasks WHERE project_id = %s AND title = %s",
                (pid, t["title"])
            )
            if not existing_task:
                db.execute(
                    """INSERT INTO tasks (project_id, title, description, assigned_to, status, priority, created_by)
                       VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                    (pid, t["title"], t["desc"], t["assigned_to"], t["status"], t["priority"], p["owner_id"])
                )

    # Seed sample invitations & applications for collaboration realism on other projects
    p3 = db.query_one("SELECT id FROM projects WHERE title LIKE '%Automated Code Plagiarism%'")
    if p3:
        existing_app = db.query_one(
            "SELECT id FROM project_applications WHERE project_id = %s AND applicant_id = %s",
            (p3["id"], ananya_id)
        )
        if not existing_app:
            db.execute(
                """INSERT INTO project_applications (project_id, applicant_id, owner_id, message, status)
                   VALUES (%s, %s, %s, %s, 'pending')""",
                (p3["id"], ananya_id, pooja_id, "I can help optimize the AST tokenizer and secure the code analysis pipeline.")
            )

    p4 = db.query_one("SELECT id FROM projects WHERE title LIKE '%IoT-Based Smart Campus Energy%'")
    if p4:
        existing_inv = db.query_one(
            "SELECT id FROM invitations WHERE project_id = %s AND recipient_id = %s",
            (p4["id"], vikram_id)
        )
        if not existing_inv:
            db.execute(
                """INSERT INTO invitations (project_id, sender_id, recipient_id, message, status)
                   VALUES (%s, %s, %s, %s, 'pending')""",
                (p4["id"], rohan_id, vikram_id, "Would you like to build the time-series analytics backend for our microgrid project?")
            )

    # Seed matching invitations & applications for Varshitha R and Thanushree R
    varshitha_id = student_ids["varshitha@student.edu"]
    thanushree_id = student_ids["thanushree@student.edu"]

    def _ensure_notification(uid, msg):
        existing_n = db.query_one(
            "SELECT id FROM notifications WHERE user_id = %s AND message = %s",
            (uid, msg)
        )
        if not existing_n:
            db.execute(
                "INSERT INTO notifications (user_id, message, is_read) VALUES (%s, %s, 0)",
                (uid, msg)
            )

    def _ensure_member(pid, uid):
        existing_tm = db.query_one(
            "SELECT id FROM team_members WHERE project_id = %s AND student_id = %s",
            (pid, uid)
        )
        if not existing_tm:
            db.execute(
                "INSERT INTO team_members (project_id, student_id, role) VALUES (%s, %s, 'Member')",
                (pid, uid)
            )

    # Varshitha R: Accepted invitation from Maya Patel to Smart Campus Event Navigator (matches HTML, CSS, JavaScript, UI/UX)
    p2 = db.query_one("SELECT id, title FROM projects WHERE title LIKE '%Smart Campus Event Navigator%'")
    if p2:
        existing_inv = db.query_one(
            "SELECT id, status FROM invitations WHERE project_id = %s AND recipient_id = %s",
            (p2["id"], varshitha_id)
        )
        if not existing_inv:
            db.execute(
                """INSERT INTO invitations (project_id, sender_id, recipient_id, message, status, decided_at)
                   VALUES (%s, %s, %s, %s, 'accepted', CURRENT_TIMESTAMP)""",
                (
                    p2["id"],
                    maya_id,
                    varshitha_id,
                    "Your HTML, CSS, JavaScript, UI Design, and Figma skills are a strong match for our Smart Campus Event Navigator frontend!"
                )
            )
        elif existing_inv.get("status") != "accepted":
            db.execute(
                "UPDATE invitations SET status = 'accepted', decided_at = CURRENT_TIMESTAMP WHERE id = %s",
                (existing_inv["id"],)
            )
        _ensure_member(p2["id"], varshitha_id)
        _ensure_notification(
            varshitha_id,
            f"You accepted the invitation from Maya Patel and joined project '{p2['title']}'."
        )

    # Varshitha R: Accepted application to Kavya Nair's Decentralized Academic Credential Verification (matches JavaScript)
    p5 = db.query_one("SELECT id, title FROM projects WHERE title LIKE '%Decentralized Academic Credential%'")
    if p5:
        existing_app = db.query_one(
            "SELECT id, status FROM project_applications WHERE project_id = %s AND applicant_id = %s",
            (p5["id"], varshitha_id)
        )
        if not existing_app:
            db.execute(
                """INSERT INTO project_applications (project_id, applicant_id, owner_id, message, status, decided_at)
                   VALUES (%s, %s, %s, %s, 'accepted', CURRENT_TIMESTAMP)""",
                (
                    p5["id"],
                    varshitha_id,
                    kavya_id,
                    "I would love to design and build the JavaScript verification portal and UI/UX flows using Figma, HTML, and CSS."
                )
            )
        elif existing_app.get("status") != "accepted":
            db.execute(
                "UPDATE project_applications SET status = 'accepted', decided_at = CURRENT_TIMESTAMP WHERE id = %s",
                (existing_app["id"],)
            )
        _ensure_member(p5["id"], varshitha_id)
        _ensure_notification(
            varshitha_id,
            f"Your application to join project '{p5['title']}' has been accepted!"
        )

    # Thanushree R: Accepted invitation from Liam Davis to Hospital Patient Health Triage (matches Python, Pandas)
    p6 = db.query_one("SELECT id, title FROM projects WHERE title LIKE '%Hospital Patient Health Triage%'")
    if p6:
        existing_inv = db.query_one(
            "SELECT id, status FROM invitations WHERE project_id = %s AND recipient_id = %s",
            (p6["id"], thanushree_id)
        )
        if not existing_inv:
            db.execute(
                """INSERT INTO invitations (project_id, sender_id, recipient_id, message, status, decided_at)
                   VALUES (%s, %s, %s, %s, 'accepted', CURRENT_TIMESTAMP)""",
                (
                    p6["id"],
                    liam_id,
                    thanushree_id,
                    "Your Python, Pandas, Data Analysis, and Visualization skills fit our Hospital Patient Health Triage analytics pipeline!"
                )
            )
        elif existing_inv.get("status") != "accepted":
            db.execute(
                "UPDATE invitations SET status = 'accepted', decided_at = CURRENT_TIMESTAMP WHERE id = %s",
                (existing_inv["id"],)
            )
        _ensure_member(p6["id"], thanushree_id)
        _ensure_notification(
            thanushree_id,
            f"You accepted the invitation from Liam Davis and joined project '{p6['title']}'."
        )

    # Thanushree R: Accepted application to Alex Chen's AI Resume Screening & Ranking Engine (matches Python, MySQL)
    p1 = db.query_one("SELECT id, title FROM projects WHERE title LIKE '%AI Resume Screening%'")
    if p1:
        existing_app = db.query_one(
            "SELECT id, status FROM project_applications WHERE project_id = %s AND applicant_id = %s",
            (p1["id"], thanushree_id)
        )
        if not existing_app:
            db.execute(
                """INSERT INTO project_applications (project_id, applicant_id, owner_id, message, status, decided_at)
                   VALUES (%s, %s, %s, %s, 'accepted', CURRENT_TIMESTAMP)""",
                (
                    p1["id"],
                    thanushree_id,
                    alex_id,
                    "I can contribute with Python, MySQL database design, and data visualization for the candidate ranking dashboard."
                )
            )
        elif existing_app.get("status") != "accepted":
            db.execute(
                "UPDATE project_applications SET status = 'accepted', decided_at = CURRENT_TIMESTAMP WHERE id = %s",
                (existing_app["id"],)
            )
        _ensure_member(p1["id"], thanushree_id)
        _ensure_notification(
            thanushree_id,
            f"Your application to join project '{p1['title']}' has been accepted!"
        )

    print(f"[+] Successfully seeded {len(projects_data)} projects (10 Active Student Projects + 10 Reality Checker Projects).")
    print("==============================================================================")
    print("  ACADEMIC PORTAL POPULATION SUMMARY:")
    print("  - Admin Account:")
    print(f"      {demo_admin_email} (password managed via .env / never printed)")
    print("  - 17 Students (Password for all: Student@2026):")
    print("      Approved (12):")
    print("        alex@student.edu, maya@student.edu, liam@student.edu, pooja@student.edu,")
    print("        aarav.sharma@student.edu, ananya.iyer@student.edu, rohan.kulkarni@student.edu,")
    print("        sneha.reddy@student.edu, kavya.nair@student.edu, vikram.malhotra@student.edu,")
    print("        varshitha@student.edu, thanushree@student.edu")
    print("      Pending (3) [View & Approve in Admin Dashboard]:")
    print("        john.pending@student.edu, divya.menon@student.edu, karthik.verma@student.edu")
    print("      Rejected (2) [View in Admin Dashboard Under 'Rejected']: ")
    print("        rahul.deshmukh@student.edu, meera.joshi@student.edu")
    print("  - Projects:")
    print("      10 Active student collaboration projects with tasks, teams, and applications")
    print("      20 Comprehensive projects stored for Originality / Reality Checker comparison")
    print("==============================================================================")

if __name__ == "__main__":
    seed_demo()
